import secrets

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError

from app.enterprise import schema as s
from app.enterprise.db import connect, health
from app.enterprise.seed import seed


def test_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXORA_DB", "sqlite:///" + str(tmp_path / "test.db"))
    monkeypatch.delenv("NEXORA_PASSWORD_FILE", raising=False)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    engine = connect()
    health(engine)
    with engine.begin() as db:
        assert seed(db, secrets.token_urlsafe(32))
        assert not seed(db, "unused")
        for table, count in [
            (s.employees, 1000),
            (s.departments, 8),
            (s.leave, 5000),
            (s.claims, 5000),
            (s.tickets, 2000),
            (s.invoices, 50),
            (s.documents, 35),
        ]:
            assert db.scalar(select(func.count()).select_from(table)) == count
    with pytest.raises(IntegrityError), engine.begin() as db:
        db.execute(s.balances.update().values(used=-1))
    engine.dispose()
    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
