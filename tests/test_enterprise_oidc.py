"""Use a synthetic signed IdP response and real Authlib state/claim validation."""

import secrets
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from authlib.integrations.starlette_client import StarletteOAuth2App
from fastapi import FastAPI
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import RSAKey

from app.enterprise import federation, schema
from app.enterprise.db import connect
from app.enterprise.seed import seed


def test_federated_identity(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXORA_COOKIE_SECURE", "true")
    engine = connect("sqlite:///" + str(tmp_path / "oidc.db"))
    schema.metadata.create_all(engine)
    with engine.begin() as db:
        seed(db, secrets.token_urlsafe())
    config = federation.Federation(
        issuer="https://id.example.invalid",
        callback="https://testserver/api/sso/callback",
        client_id="nx",
        client_secret=secrets.token_urlsafe(),
        session_secret=secrets.token_urlsafe(40),
        subjects={"test-subject": "employee"},
        required_acr="mfa",
        local_login=False,
    )
    with pytest.raises(ValueError):
        federation.validate(config.model_copy(update={"issuer": "http://id.invalid"}))
    key = RSAKey.generate_key(2048, parameters={"kid": "demo"})

    async def metadata(self):
        return {
            "issuer": config.issuer,
            "authorization_endpoint": config.issuer + "/authorize",
            "token_endpoint": config.issuer + "/token",
            "jwks_uri": config.issuer + "/jwks",
            "jwks": {"keys": [key.as_dict(private=False)]},
            "id_token_signing_alg_values_supported": ["RS256"],
        }

    claims = {}

    async def token(self, **kwargs):
        assert kwargs["code_verifier"]
        return {
            "id_token": jwt.encode({"alg": "RS256", "kid": "demo"}, claims, key),
            "access_token": "fixture",
        }

    monkeypatch.setattr(StarletteOAuth2App, "load_server_metadata", metadata)
    monkeypatch.setattr(StarletteOAuth2App, "fetch_access_token", token)
    app = FastAPI()
    federation.install(app, engine, federation.validate(config))
    with TestClient(
        app, base_url="https://testserver", follow_redirects=False
    ) as client:
        assert client.get("/api/auth-options").json() == {"sso": True, "local": False}
        callback = "/api/sso/callback"
        assert (
            client.get(
                callback, params={"state": "missing", "code": "demo"}
            ).status_code
            == 401
        )
        for override, status in [
            ({"nonce": "wrong"}, 401),
            ({"aud": "other"}, 401),
            ({"iss": "https://other.invalid"}, 401),
            ({"sub": "not-linked"}, 403),
            ({"acr": "single"}, 403),
            ({}, 303),
        ]:
            start = client.get("/api/sso/start")
            params = parse_qs(urlsplit(start.headers["location"]).query)
            assert params["code_challenge_method"] == ["S256"]
            now = int(time.time())
            claims = {
                "iss": config.issuer,
                "sub": "test-subject",
                "aud": "nx",
                "exp": now + 120,
                "iat": now,
                "nonce": params["nonce"][0],
                "acr": "mfa",
                **override,
            }
            r = client.get(
                callback, params={"state": params["state"][0], "code": "demo"}
            )
            assert r.status_code == status, r.text
            assert ("nx_access" in r.cookies) == (status == 303)
    engine.dispose()
