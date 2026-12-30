"""Create once; never replace the credential of an initialized volume."""

import os
import secrets
from pathlib import Path

folder = Path(".secrets")
folder.mkdir(mode=0o700, exist_ok=True)
try:
    with os.fdopen(
        os.open(folder / "postgres.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
        "w",
    ) as f:
        f.write(secrets.token_urlsafe(36))
except FileExistsError:
    print("Preserving existing database secret")

try:
    with os.fdopen(
        os.open(folder / "documents.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
        "w",
    ) as f:
        f.write(secrets.token_urlsafe(32) + "=")
except FileExistsError:
    print("Preserving existing document key")

try:
    with os.fdopen(
        os.open(folder / "grafana.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
        "w",
    ) as f:
        f.write(secrets.token_urlsafe(36))
except FileExistsError:
    print("Preserving existing dashboard secret")

try:
    with os.fdopen(
        os.open(folder / "runtime.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
        "w",
    ) as f:
        f.write(secrets.token_urlsafe(36))
except FileExistsError:
    print("Preserving existing runtime secret")
