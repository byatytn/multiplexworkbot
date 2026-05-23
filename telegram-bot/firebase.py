import os
import json
import asyncio
from datetime import datetime
from functools import partial

import firebase_admin
from firebase_admin import credentials, firestore

from config import (
    FIREBASE_CREDENTIALS_PATH,
    ADMINS_COLLECTION,
    WORKERS_COLLECTION,
    META_COLLECTION,
    COUNTERS_DOC,
)

_db = None


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------

def _init_firebase() -> firestore.Client:
    global _db
    if _db is not None:
        return _db

    creds_json = os.getenv("FIREBASE_CREDENTIALS_JSON")
    if creds_json:
        cred_dict = json.loads(creds_json)
        cred = credentials.Certificate(cred_dict)
    else:
        cred = credentials.Certificate(FIREBASE_CREDENTIALS_PATH)

    if not firebase_admin._apps:
        firebase_admin.initialize_app(cred)

    _db = firestore.client()
    return _db


def get_db() -> firestore.Client:
    return _init_firebase()


async def _run(func, *args, **kwargs):
    """Run a blocking Firestore call in a thread-pool executor."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, partial(func, *args, **kwargs))


# ---------------------------------------------------------------------------
# Auto-increment counter  (uses firestore.transactional correctly)
# ---------------------------------------------------------------------------

def _next_worker_id(db: firestore.Client) -> int:
    """
    Atomically increment the workers counter and return the new value.
    Uses firestore.transactional so concurrent submissions never get the same ID.
    """
    meta_ref = db.collection(META_COLLECTION).document(COUNTERS_DOC)

    @firestore.transactional
    def _increment(transaction):
        snap = meta_ref.get(transaction=transaction)
        current = snap.get("workersCount") if snap.exists else 0
        new_id = current + 1
        transaction.set(meta_ref, {"workersCount": new_id}, merge=True)
        return new_id

    transaction = db.transaction()
    return _increment(transaction)


# ---------------------------------------------------------------------------
# Admins  (supports both telegramId and telegram_id field names)
# ---------------------------------------------------------------------------

def _resolve_telegram_id(doc: dict) -> int | None:
    """Return the admin's Telegram ID regardless of which field name was used."""
    return doc.get("telegramId") or doc.get("telegram_id")


async def get_all_admins() -> list[dict]:
    db = get_db()

    def _fetch():
        return [doc.to_dict() for doc in db.collection(ADMINS_COLLECTION).stream()]

    return await _run(_fetch)


async def add_admin(telegram_id: int, name: str) -> None:
    db = get_db()

    def _add():
        db.collection(ADMINS_COLLECTION).document(str(telegram_id)).set(
            {"telegramId": telegram_id, "name": name}
        )

    await _run(_add)


async def is_admin(telegram_id: int) -> bool:
    """Check whether a given Telegram user is registered as an admin."""
    db = get_db()

    def _check():
        doc = db.collection(ADMINS_COLLECTION).document(str(telegram_id)).get()
        return doc.exists

    return await _run(_check)


# ---------------------------------------------------------------------------
# Workers  (camelCase fields, numeric IDs, status)
# ---------------------------------------------------------------------------

async def save_worker(data: dict) -> int:
    """
    Save a new worker application with an auto-incremented numeric ID.
    Returns the numeric worker ID.
    """
    db = get_db()

    def _save():
        worker_id = _next_worker_id(db)
        db.collection(WORKERS_COLLECTION).document(str(worker_id)).set(
            {
                "workerId": worker_id,
                "fullName": data["fullName"],
                "age": data["age"],
                "phone": data["phone"],
                "comment": data.get("comment", ""),
                "telegramUserId": data["telegramUserId"],
                "status": "open",
                "createdAt": datetime.utcnow().isoformat(),
            }
        )
        return worker_id

    return await _run(_save)


async def get_worker(worker_id: int) -> dict | None:
    """Fetch a single worker document by its numeric ID."""
    db = get_db()

    def _get():
        doc = db.collection(WORKERS_COLLECTION).document(str(worker_id)).get()
        return doc.to_dict() if doc.exists else None

    return await _run(_get)


async def get_all_workers() -> list[dict]:
    """Fetch all workers sorted by workerId descending (newest first)."""
    db = get_db()

    def _fetch():
        return [
            doc.to_dict()
            for doc in db.collection(WORKERS_COLLECTION)
            .order_by("workerId", direction=firestore.Query.DESCENDING)
            .stream()
        ]

    return await _run(_fetch)


async def update_worker_status(worker_id: int, status: str) -> None:
    """Update a worker's status ('open' or 'closed'). Never deletes the document."""
    db = get_db()

    def _update():
        db.collection(WORKERS_COLLECTION).document(str(worker_id)).update(
            {"status": status}
        )

    await _run(_update)
