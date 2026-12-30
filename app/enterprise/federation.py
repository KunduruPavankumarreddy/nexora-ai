"""Optional explicit OIDC trust. No automatic account linking or IdP role imports."""

import json
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlsplit

from authlib.integrations.starlette_client import OAuth
from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool
from starlette.middleware.sessions import SessionMiddleware

from . import identity
from . import schema as s


class Federation(BaseModel, extra="forbid"):
    issuer: str
    callback: str
    client_id: str = Field(min_length=1)
    client_secret: SecretStr = Field(min_length=16)
    session_secret: SecretStr = Field(min_length=32)
    subjects: dict[str, str] = Field(min_length=1)
    required_acr: str | None = None
    local_login: bool = True


def validate(config):
    for url in [config.issuer, config.callback]:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("HTTPS endpoints required")
    if urlsplit(config.callback).path != "/api/sso/callback":
        raise ValueError("Invalid callback path")
    if os.getenv("NEXORA_COOKIE_SECURE", "true") != "true":
        raise ValueError("Secure cookies required for SSO")
    return config


def settings():
    file = os.getenv("NEXORA_OIDC_FILE")
    if not file:
        return None
    try:
        return validate(
            Federation.model_validate(
                json.loads(Path(file).read_text(encoding="utf-8"))
            )
        )
    except (ValueError, OSError):
        raise RuntimeError("Invalid private identity configuration") from None


def complete(db, config, claims, response):
    subject = claims.get("sub")
    if (
        claims.get("iss") != config.issuer
        or not isinstance(subject, str)
        or not subject
        or subject not in config.subjects
    ):
        raise HTTPException(403, "Identity not provisioned")
    if config.required_acr and claims.get("acr") != config.required_acr:
        raise HTTPException(403, "Additional authentication required")
    uid = db.scalar(
        select(s.users.c.id).where(
            s.users.c.login == config.subjects[subject], s.users.c.enabled.is_(True)
        )
    )
    if not uid:
        raise HTTPException(403, "Identity not provisioned")
    identity.issue(db, response, uid, int(time.time()) + 28800)
    identity.record(db, uid, "federation.signed_in")


def install(app, engine, config):
    @app.get("/api/auth-options")
    def options():
        return {"sso": bool(config), "local": config is None or config.local_login}

    if not config:
        return
    app.add_middleware(
        SessionMiddleware,
        session_cookie="nx_flow",
        secret_key=config.session_secret.get_secret_value(),
        max_age=300,
        https_only=True,
        same_site="lax",
        path="/api/sso",
    )
    client = OAuth().register(
        "nexora",
        client_id=config.client_id,
        client_secret=config.client_secret.get_secret_value(),
        server_metadata_url=config.issuer.rstrip("/")
        + "/.well-known/openid-configuration",
        client_kwargs={
            "scope": "openid",
            "code_challenge_method": "S256",
            "timeout": 8,
        },
    )

    @app.get("/api/sso/start")
    async def begin(request: Request):
        request.session.clear()
        metadata = await client.load_server_metadata()
        if metadata.get("issuer") != config.issuer or any(
            urlsplit(metadata.get(k, "")).scheme != "https"
            for k in ["authorization_endpoint", "token_endpoint", "jwks_uri"]
        ):
            raise HTTPException(503, "Identity service unavailable")
        kwargs = {"nonce": secrets.token_urlsafe(32)}
        if config.required_acr:
            kwargs["acr_values"] = config.required_acr
        return await client.authorize_redirect(request, config.callback, **kwargs)

    @app.get("/api/sso/callback")
    async def callback(request: Request):
        try:
            token = await client.authorize_access_token(
                request,
                claims_options={"iss": {"essential": True, "value": config.issuer}},
                leeway=30,
            )
        except Exception:  # noqa: BLE001 - provider details and tokens must not be reflected
            raise HTTPException(401, "Sign-in failed") from None
        finally:
            request.session.clear()
        if not token.get("id_token") or not token.get("userinfo"):
            raise HTTPException(401, "Identity token required")
        response = RedirectResponse("/", status_code=303)

        def persist():
            with engine.begin() as db:
                identity.revoke_presented(db, request)
                complete(db, config, token["userinfo"], response)

        await run_in_threadpool(persist)
        return response
