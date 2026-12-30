"""Real discovery, code exchange and JWKS over loopback TLS. Not real MFA."""

import base64
import hashlib
import ipaddress
import json
import secrets
import ssl
import threading
import time
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import RSAKey
from sqlalchemy import select

from app.enterprise import federation, schema
from app.enterprise.db import connect
from app.enterprise.seed import seed


def local_tls(tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .issuer_name(name)
        .subject_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            ),
            False,
        )
        .sign(key, hashes.SHA256())
    )
    trust = tmp_path / "trust.pem"
    private = tmp_path / "server.key"
    trust.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(trust, private)
    private.unlink()
    return context, trust


def test_local_oidc_roundtrip(monkeypatch, tmp_path):
    tls, trust = local_tls(tmp_path)
    monkeypatch.setenv("SSL_CERT_FILE", str(trust))
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("NEXORA_COOKIE_SECURE", "true")
    signing = RSAKey.generate_key(2048, parameters={"kid": "fixture"})
    codes = {}
    seen = []
    callback = "https://testserver/api/sso/callback"
    secret = secrets.token_urlsafe()

    class Provider(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, body):
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlsplit(self.path)
            seen.append(path.path)
            if path.path == "/.well-known/openid-configuration":
                self.reply(
                    {
                        "issuer": issuer,
                        "authorization_endpoint": issuer + "/authorize",
                        "token_endpoint": issuer + "/token",
                        "jwks_uri": issuer + "/keys",
                        "id_token_signing_alg_values_supported": ["RS256"],
                    }
                )
            elif path.path == "/keys":
                self.reply({"keys": [signing.as_dict(private=False)]})
            elif path.path == "/authorize":
                q = parse_qs(path.query)
                if (
                    q.get("redirect_uri") != [callback]
                    or q.get("client_id") != ["nx"]
                    or q.get("code_challenge_method") != ["S256"]
                    or q.get("acr_values") != ["test-mfa"]
                ):
                    self.send_error(400)
                    return
                code = secrets.token_urlsafe()
                codes[code] = q
                self.send_response(302)
                self.send_header(
                    "Location",
                    callback + "?" + urlencode({"code": code, "state": q["state"][0]}),
                )
                self.end_headers()
            else:
                self.send_error(404)

        def do_POST(self):
            seen.append(self.path)
            body = parse_qs(
                self.rfile.read(int(self.headers["Content-Length"])).decode()
            )
            q = codes.pop(body["code"][0], None)
            challenge = (
                base64.urlsafe_b64encode(
                    hashlib.sha256(body["code_verifier"][0].encode()).digest()
                )
                .decode()
                .rstrip("=")
            )
            expected = "Basic " + base64.b64encode(("nx:" + secret).encode()).decode()
            if (
                self.path != "/token"
                or not q
                or q["code_challenge"] != [challenge]
                or self.headers.get("Authorization") != expected
                or body.get("redirect_uri") != [callback]
            ):
                self.send_error(400)
                return
            now = int(time.time())
            claims = {
                "iss": issuer,
                "sub": "synthetic",
                "aud": "nx",
                "iat": now,
                "exp": now + 90,
                "nonce": q["nonce"][0],
                "acr": "test-mfa",
                "roles": ["Administrator"],
            }
            self.reply(
                {
                    "access_token": secrets.token_urlsafe(),
                    "token_type": "Bearer",
                    "id_token": jwt.encode(
                        {"alg": "RS256", "kid": "fixture"}, claims, signing
                    ),
                }
            )

    db = connect("sqlite:///" + str(tmp_path / "oidc.db"))
    schema.metadata.create_all(db)
    with db.begin() as con:
        seed(con, secrets.token_urlsafe())
    with ThreadingHTTPServer(("127.0.0.1", 0), Provider) as server:
        issuer = f"https://127.0.0.1:{server.server_port}"
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            config = federation.Federation(
                issuer=issuer,
                callback=callback,
                client_id="nx",
                client_secret=secret,
                session_secret=secrets.token_urlsafe(40),
                subjects={"synthetic": "employee"},
                required_acr="test-mfa",
                local_login=False,
            )
            app = FastAPI()
            federation.install(app, db, federation.validate(config))
            with TestClient(
                app, base_url="https://testserver", follow_redirects=False
            ) as browser:
                start = browser.get("/api/sso/start")
                assert start.status_code in (302, 307)
                target = httpx.get(
                    start.headers["location"],
                    verify=ssl.create_default_context(cafile=str(trust)),
                    trust_env=False,
                )
                assert target.status_code == 302
                result = browser.get(target.headers["location"])
                assert result.status_code == 303 and "nx_access" in result.cookies
                assert browser.get(target.headers["location"]).status_code == 401
                assert seen == [
                    "/.well-known/openid-configuration",
                    "/authorize",
                    "/token",
                    "/keys",
                ]
                with db.connect() as con:
                    assert con.scalars(
                        select(schema.users.c.login).join(schema.sessions)
                    ).all() == ["employee"]
        finally:
            server.shutdown()
            thread.join(timeout=5)
            db.dispose()
