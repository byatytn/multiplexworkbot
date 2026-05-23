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
    APPLICATIONS_COLLECTION,
)

_db = None


def _init_firebase() -> firestore.Client:
    """Initialize Firebase app and return Firestore client."""
    global _db
    if _db is not None:
        return _db

    # Support inline JSON credentials via env var (useful for Railway/Replit)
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
    """Return the Firestore client, initializing if needed."""
    return _init_firebase()


# ---------------------------------------------------------------------------
# Helper: run blocking Firestore calls in a thread pool
# ---------------------------------------------------------------------------

async def _run(func, *args, **kwargs):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, partial(func, *args, **kwargs))


# ---------------------------------------------------------------------------
# Admins
# ---------------------------------------------------------------------------

async def get_all_admins() -> list[dict]:
    """Fetch all admin documents from Firestore."""
    db = get_db()

    def _fetch():
        return [doc.to_dict() for doc in db.collection(ADMINS_COLLECTION).stream()]

    return await _run(_fetch)


async def add_admin(telegram_id: int, name: str) -> None:
    """Add a new admin document to Firestore."""
    db = get_db()

    def _add():
        db.collection(ADMINS_COLLECTION).document(str(telegram_id)).set(
            {"telegram_id": telegram_id, "name": name}
        )

    await _run(_add)


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------

async def save_application(data: dict) -> str:
    """
    Save a new application to Firestore.
    Returns the generated application_id.
    """
    db = get_db()

    def _save():
        ref = db.collection(APPLICATIONS_COLLECTION).document()
        application_id = ref.id
        ref.set(
            {
                "application_id": application_id,
                "full_name": data["full_name"],
                "age": data["age"],
                "phone": data["phone"],
                "comment": data.get("comment", ""),
                "telegram_user_id": data["telegram_user_id"],
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        return application_id

    return await _run(_save)


async def get_application(application_id: str) -> dict | None:
    """Fetch a single application by its ID."""
    db = get_db()

    def _get():
        doc = db.collection(APPLICATIONS_COLLECTION).document(application_id).get()
        return doc.to_dict() if doc.exists else None

    return await _run(_get)


async def get_all_applications() -> list[dict]:
    """Fetch all applications, ordered by creation time descending."""
    db = get_db()

    def _fetch():
        return [
            doc.to_dict()
            for doc in db.collection(APPLICATIONS_COLLECTION)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .stream()
        ]

    return await _run(_fetch)
