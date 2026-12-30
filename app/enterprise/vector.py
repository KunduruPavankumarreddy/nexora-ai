"""Disposable Qdrant dense rank. Only vectors and opaque version IDs leave the app."""

import os
from functools import lru_cache
from threading import Lock
from uuid import UUID, uuid5

import numpy as np
from prometheus_client import Counter
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ApiException

from app.observability.tracing import span
from app.rag.fusion import hybrid, reviewable

from .resilience import Cooldown

replica = Cooldown()
COLLECTION = "nexora_minilm_v1"
counts = Counter("nexora_vector_search", "Dense rank backend", ["backend"])
initializing = Lock()


@lru_cache(maxsize=1)
def client():
    return QdrantClient(url="http://qdrant:6333", timeout=2, check_compatibility=False)


def by_version(versions):
    return models.Filter(
        must=[
            models.FieldCondition(
                key="version", match=models.MatchAny(any=list(versions))
            )
        ]
    )


def point(row):
    return str(uuid5(UUID(row[1]), str(row[4])))


def dense_order(service, query_vector, rows):
    # Versions come only from SQL after the user and organization predicates.
    with initializing:
        if not service.collection_exists(COLLECTION):
            service.create_collection(
                COLLECTION,
                vectors_config=models.VectorParams(
                    size=384, distance=models.Distance.COSINE
                ),
            )
    lookup = {point(r): r for r in rows}
    known = service.retrieve(
        COLLECTION, list(lookup), with_payload=False, with_vectors=False
    )
    missing = lookup.keys() - {str(p.id) for p in known}
    if missing:
        service.upsert(
            COLLECTION,
            [
                models.PointStruct(
                    id=k,
                    vector=np.frombuffer(lookup[k][6], dtype="<f4").tolist(),
                    payload={"version": lookup[k][1]},
                )
                for k in missing
            ],
            wait=True,
        )
    matches = service.query_points(
        COLLECTION,
        query=query_vector.tolist(),
        query_filter=by_version({r[1] for r in rows}),
        limit=len(rows),
        with_payload=False,
        with_vectors=False,
    ).points
    if {str(p.id) for p in matches} != lookup.keys():
        raise ValueError("Incomplete dense ranking")
    return {
        (lookup[str(p.id)][1], lookup[str(p.id)][4]): n
        for n, p in enumerate(matches, 1)
    }


def rank(query, vector, rows):
    order = None
    if os.getenv("NEXORA_QDRANT") == "true" and rows and replica.allowed():
        success = False
        try:
            with span("rag", "qdrant"):
                order = dense_order(client(), vector, rows)
            success = True
            counts.labels("qdrant").inc()
        except (ApiException, ValueError, OSError):
            counts.labels("fallback").inc()
        finally:
            replica.finish(success)
    # Preserve the four-candidate boundary and exact authorization snapshot.
    # Screening plus a one-passage check can only remove candidates.
    return reviewable(query, hybrid(query, vector, rows, dense=order))


def invalidate(version):
    if os.getenv("NEXORA_QDRANT") == "true" and version:
        try:
            service = client()
            if service.collection_exists(COLLECTION):
                service.delete(COLLECTION, by_version([version]), wait=True)
        except (ApiException, ValueError, OSError):
            # SQL revision exclusion already took effect. The replica is volatile.
            counts.labels("delete_error").inc()
