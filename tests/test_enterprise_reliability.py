import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from cryptography.fernet import Fernet
from redis import ConnectionError as RedisUnavailable

from app.enterprise import cache, vector
from app.enterprise.resilience import Cooldown


def test_one_recovery_probe():
    now = [0]
    circuit = Cooldown(clock=lambda: now[0])
    assert circuit.allowed()
    circuit.finish(False)
    assert not circuit.allowed()
    now[0] = 15
    with ThreadPoolExecutor(4) as pool:
        assert sum(pool.map(lambda _: circuit.allowed(), range(12))) == 1
    circuit.finish(True)
    assert circuit.allowed()


def test_cache_is_local_during_failure_and_rejects_tampering(monkeypatch):
    now = [0]
    cipher = Fernet(Fernet.generate_key())
    monkeypatch.setattr(cache, "key", lambda: cipher)

    class Replica:
        calls = 0
        payload = None

        def get(self, k):
            self.calls += 1
            if self.calls == 1:
                raise RedisUnavailable()
            return self.payload

        def setex(self, k, ttl, payload):
            self.calls += 1
            self.payload = payload

    remote = Replica()
    c = cache.PolicyCache(limit=1, remote=remote)
    c.cooldown = Cooldown(clock=lambda: now[0])
    assert c.lookup("a") is None
    c.save("a", {"answer": "alpha"})
    assert c.lookup("a") == {"answer": "alpha"}
    assert c.lookup("b") is None and remote.calls == 1
    now[0] = 16
    c.save("b", {"answer": "bravo"})
    assert b"bravo" not in remote.payload
    assert c.lookup("a") is None
    c.entries.clear()
    assert c.lookup("b") == {"answer": "bravo"}
    remote.payload = cipher.encrypt(json.dumps(None).encode())
    assert c.lookup("b") is None
    remote.payload = b"invalid"
    assert c.lookup("b") is None
    assert c.stats["cache_errors"] == 3


def test_qdrant_failure_falls_back_to_scoped_rows(monkeypatch):
    calls = []

    def down():
        calls.append(1)
        raise OSError()

    monkeypatch.setenv("NEXORA_QDRANT", "true")
    monkeypatch.setattr(vector, "client", down)
    monkeypatch.setattr(vector, "replica", Cooldown())
    v = np.eye(1, 384, dtype="<f4")[0]
    rows = [("one", "a" * 32, "text", 1, 1, "Falcon has 12 seats.", v.tobytes())]
    for _ in range(2):
        result = vector.rank("Falcon seats", v, rows)
        assert [c["source"] for c in result] == ["one"]
    assert len(calls) == 1


def test_local_http_context_keeps_verification_enabled():
    import ssl

    from app.rag.provider import LOCAL_CONTEXT

    assert LOCAL_CONTEXT.check_hostname
    assert LOCAL_CONTEXT.verify_mode == ssl.CERT_REQUIRED
