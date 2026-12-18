import json
import time
import uuid

import redis
from sqlalchemy import func, select

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.storage import get_object
from app.documents.models import Chunk, Clause, DocumentVersion, Job, OutboxEvent, utc_now
from app.documents.parser import chunk_text, parse_clauses

STREAM = "regintel:ingestion"
GROUP = "ingestion-workers"
CONSUMER = "worker-1"
MAX_ATTEMPTS = 3


def get_redis() -> redis.Redis:
    return redis.Redis(host=settings.redis_host, port=settings.redis_port, decode_responses=True)


def relay_outbox(r: redis.Redis) -> int:
    published = 0
    with SessionLocal() as db:
        events = db.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.published_at.is_(None))
            .order_by(OutboxEvent.created_at)
            .limit(20)
        ).all()
        for ev in events:
            r.xadd(
                STREAM,
                {
                    "event_id": str(ev.id),
                    "event_type": ev.event_type,
                    "payload": json.dumps(ev.payload),
                },
            )
            ev.published_at = utc_now()
            published += 1
        db.commit()
    return published


def ingest_version(db, version: DocumentVersion) -> None:
    raw = get_object(version.storage_key)
    for pc in parse_clauses(raw):
        clause = Clause(
            tenant_id=version.tenant_id,
            version_id=version.id,
            path=pc.path,
            text=pc.text,
            order_index=pc.order_index,
        )
        db.add(clause)
        db.flush()
        for piece in chunk_text(pc.text):
            db.add(
                Chunk(
                    tenant_id=version.tenant_id,
                    version_id=version.id,
                    clause_id=clause.id,
                    text=piece,
                    token_count=len(piece.split()),
                    search_vector=func.to_tsvector("english", piece),
                )
            )


def process_message(r: redis.Redis, msg_id: str, fields: dict[str, str]) -> None:
    payload = json.loads(fields["payload"])
    version_id = uuid.UUID(payload["version_id"])
    idem_key = f"{version_id}:ingest:v1"

    with SessionLocal() as db:
        job = db.scalar(select(Job).where(Job.idempotency_key == idem_key))
        if job and job.status == "SUCCEEDED":
            r.xack(STREAM, GROUP, msg_id)
            return

        if not job:
            job = Job(job_type="ingest", idempotency_key=idem_key, status="RUNNING", attempts=1)
            db.add(job)
        else:
            job.status = "RUNNING"
            job.attempts += 1
        db.commit()

        try:
            version = db.get(DocumentVersion, version_id)
            if not version:
                raise ValueError(f"version {version_id} not found")
            ingest_version(db, version)
            version.status = "READY"
            job.status = "SUCCEEDED"
            db.commit()
            r.xack(STREAM, GROUP, msg_id)
        except Exception as exc:
            db.rollback()
            job = db.scalar(select(Job).where(Job.idempotency_key == idem_key))
            if job:
                job.last_error = str(exc)
                job.status = "DEAD" if job.attempts >= MAX_ATTEMPTS else "FAILED_RETRYABLE"
                db.commit()


def run() -> None:
    r = get_redis()
    try:
        r.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except redis.ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise

    print(f"Ingestion worker listening on {STREAM}...")
    while True:
        relay_outbox(r)
        msgs = r.xreadgroup(GROUP, CONSUMER, {STREAM: ">"}, count=10, block=2000)
        for _, entries in msgs:
            for msg_id, fields in entries:
                process_message(r, msg_id, fields)
        time.sleep(0.5)


if __name__ == "__main__":
    run()