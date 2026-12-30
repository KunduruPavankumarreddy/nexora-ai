import numpy as np

from app.rag.fusion import hybrid, lexical


def test_lexical_and_fusion_gates():
    v = np.ones(1, dtype="<f4")
    rows = [
        ("a", "v", "text", 1, i, text, v.tobytes())
        for i, text in enumerate(
            [
                "Atlas backup retention is 35 days.",
                "Atlas backup retention is specified in the archive rule for the regional disaster recovery service.",
                "Other backup retention is 55 days.",
            ],
            1,
        )
    ]
    q = "What is Atlas backup retention?"
    scores = lexical(q, rows)
    assert scores["v", 1] > scores["v", 2]
    assert [c["part"] for c in hybrid(q, v, rows)] == [1, 2]
    rows.append(
        ("b", "w", "text", 1, 1, "Atlas backup retention is 40 days.", v.tobytes())
    )
    assert hybrid(q, v, rows) == []


def test_vector_scope():
    from uuid import uuid4

    from qdrant_client import QdrantClient

    from app.enterprise.vector import dense_order

    db = QdrantClient(":memory:")
    vec = np.eye(1, 384, dtype="<f4")[0]
    mine = ("a", uuid4().hex, "text", 1, 1, "mine", vec.tobytes())
    other = ("b", uuid4().hex, "text", 1, 1, "other", vec.tobytes())
    assert dense_order(db, vec, [other]) == {(other[1], 1): 1}
    assert dense_order(db, vec, [mine]) == {(mine[1], 1): 1}
    db.close()
