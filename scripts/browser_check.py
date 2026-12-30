"""Run the built React client against a disposable SQLite employee installation."""

import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet

from scripts.loopback import serving


def main():
    if not Path("frontend/dist/index.html").is_file():
        raise RuntimeError("Build frontend first")
    with tempfile.TemporaryDirectory() as directory:
        key = Path(directory) / "temporary.key"
        key.write_bytes(Fernet.generate_key())
        env = {
            "NEXORA_DOCUMENT_KEY": str(key),
            "NEXORA_REDIS": "false",
            "NEXORA_QDRANT": "false",
            **os.environ,
            "NEXORA_DB": "sqlite:///" + str(Path(directory) / "test.db"),
            "NEXORA_DEMO_PASSWORD": secrets.token_urlsafe(),
            "NEXORA_COOKIE_SECURE": "false",
            "TRACE_ENABLED": "false",
            "NEXORA_URL": "http://127.0.0.1:8021",
        }
        env.pop("NEXORA_PASSWORD_FILE", None)
        env.pop("NEXORA_SCREENSHOT", None)
        for module in [["alembic", "upgrade", "head"], ["app.enterprise.seed"]]:
            subprocess.run([sys.executable, "-m", *module], env=env, check=True)
        with serving("app.enterprise.api:app", env, 8021):
            subprocess.run(
                ["node", "node_modules/@playwright/test/cli.js", "test"],
                cwd="frontend",
                env=env,
                check=True,
            )
        from app.enterprise.api import engine

        engine.dispose()


if __name__ == "__main__":
    main()
