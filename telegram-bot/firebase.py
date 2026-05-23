import os
import json
import logging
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

logger = logging.getLogger(__name__)

_db = None


# ---------------------------------------------------------------------------
# Initialization & validation
# ---------------------------------------------------------------------------

def _build_credentials() -> credentials.Certificate:
    """
    Build Firebase credentials from env var (JSON string) or file path.
    Raises a clear ValueError if the credentials are missing or malformed.
    """
    creds_json = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()

    if creds_json:
        try:
            cred_dict = json.loads(creds_json)
        except json.JSONDecodeError as e:
            raise ValueError(
                "FIREBASE_CREDENTIALS_JSON is not valid JSON.\n"
                f"JSON error: {e}\n"
                "Tip: paste the entire contents of your Firebase service account key file "
                "as a single line with no extra spaces."
            ) from e

        if cred_dict.get("type") != "service_account":
            raise ValueError(
                'FIREBASE_CREDENTIALS_JSON is missing "type": "service_account".\n'
                "Make sure you downloaded the correct file: Firebase Console → "
                "Project Settings → Service Accounts → Generate new private key."
            )
        return credentials.Certificate(cred_dict)

    # Fall back to a file on disk (local dev)
    if not os.path.exists(FIREBASE_CREDENTIALS_PATH):
        raise FileNotFoundError(
            f"Firebase credentials file not found: {FIREBASE_CREDENTIALS_PATH}\n"
            "Set FIREBASE_CREDENTIALS_JSON environment variable or provide the file."
        )
    return credentials.Certificate(FIREBASE_CREDENTIALS_PATH)


def _init_firebase() -> firestore.Client:
    global _db
    if _db is not None:
        return _db

    cred = _build_credentials()

    if not firebase_admin._apps:
        firebase_admin.initialize_app(cred)

    _db = firestore.client()
    return _db


def get_db() -> firestore.Client:
    return _init_firebase()


def validate_connection() -> bool:
    """
    Call this on bot startup to eagerly validate credentials and connectivity.
    Returns True on success, False on failure (logs the full error).
    """
    try:
        db = get_db()
        # Do a lightweight read to confirm network access
        list(db.collection(ADMINS_COLLECTION).limit(1).stream())
        logger.info("✅ Firebase connected successfully.")
        return True
    except Exception as e:
        logger.error(
            "❌ Firebase connection FAILED: %s\n"
            "Check that FIREBASE_CREDENTIALS_JSON contains the full service account JSON "
            "with \"type\": \"service_account\".",
            e,
            exc_info=True,
        )
        return False


async def _run(func, *args, **kwargs):
    """Run a blocking Firestore call in a thread-pool executor."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, partial(func, *args, **kwargs))


# ---------------------------------------------------------------------------
# Auto-increment counter
# ---------------------------------------------------------------------------

def _next_worker_id(db: firestore.Client) -> int:
    """
    Atomically increment the workers counter and return the new value.
    Uses @firestore.transactional so concurrent submissions never get the same ID.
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
# Admins
# ---------------------------------------------------------------------------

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
    """
    Returns True if the user is a registered admin.
    Returns False (never raises) if Firebase is unavailable.
    """
    try:
        db = get_db()

        def _check():
            doc = db.collection(ADMINS_COLLECTION).document(str(telegram_id)).get()
            return doc.exists

        return await _run(_check)
    except Exception as e:
        logger.error("is_admin check failed for %s: %s", telegram_id, e)
        return False


# ---------------------------------------------------------------------------
# Workers
# ---------------------------------------------------------------------------

async def save_worker(data: dict) -> int:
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
    db = get_db()

    def _get():
        doc = db.collection(WORKERS_COLLECTION).document(str(worker_id)).get()
        return doc.to_dict() if doc.exists else None

    return await _run(_get)


async def get_all_workers() -> list[dict]:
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
    db = get_db()

    def _update():
        db.collection(WORKERS_COLLECTION).document(str(worker_id)).update(
            {"status": status}
        )

    await _run(_update)
