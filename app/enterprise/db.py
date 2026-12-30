import os
from pathlib import Path

from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import make_url


def database_url():
    if path := os.getenv("NEXORA_PASSWORD_FILE"):
        return make_url(os.environ["NEXORA_DB"]).set(
            password=Path(path).read_text().strip()
        )
    return make_url(os.getenv("NEXORA_DB", "sqlite:///nexora.db"))


def connect(url=None):
    url = make_url(url or database_url())
    sqlite = url.get_backend_name() == "sqlite"
    engine = create_engine(
        url,
        pool_pre_ping=True,
        hide_parameters=True,
        **(
            {"connect_args": {"check_same_thread": False, "timeout": 10}}
            if sqlite
            else {
                "pool_size": 5,
                "max_overflow": 3,
                "pool_timeout": 5,
                "connect_args": {
                    "connect_timeout": 4,
                    "options": "-c statement_timeout=15000 -c lock_timeout=4000",
                },
            }
        ),
    )
    if sqlite:

        @event.listens_for(engine, "connect")
        def foreign_keys(dbapi, record):
            dbapi.execute("PRAGMA foreign_keys=ON")

    return engine


def health(engine):
    from .schema import organizations

    with engine.connect() as db:
        db.execute(select(organizations.c.id).limit(1))
