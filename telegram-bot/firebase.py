import os
import json
import logging
import asyncio
import traceback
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
# Credentials builder
# ---------------------------------------------------------------------------

def _build_credentials() -> credentials.Certificate:
    creds_json = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()

    if creds_json:
        logger.debug("FIREBASE_CREDENTIALS_JSON length: %d chars", len(creds_json))
        try:
            cred_dict = json.loads(creds_json)
        except json.JSONDecodeError as e:
            snippet = creds_json[:120].replace("\n", "\\n")
            raise ValueError(
                f"FIREBASE_CREDENTIALS_JSON is not valid JSON.\n"
                f"JSON error: {e}\n"
                f"First 120 chars: {snippet!r}"
            ) from e

        actual_type = cred_dict.get("type", "<missing>")
        if actual_type != "service_account":
            raise ValueError(
                f'FIREBASE_CREDENTIALS_JSON has "type": "{actual_type}" '
                f'but must be "service_account".\n'
                "Fix: Firebase Console → Project Settings → Service Accounts → "
                "Generate new private key → copy full JSON."
            )

        missing = [f for f in ("project_id", "private_key", "client_email") if not cred_dict.get(f)]
        if missing:
            raise ValueError(f"FIREBASE_CREDENTIALS_JSON is missing fields: {missing}")

        logger.info(
            "Firebase credentials loaded from env — project_id=%s  client_email=%s",
            cred_dict.get("project_id"),
            cred_dict.get("client_email"),
        )
        return credentials.Certificate(cred_dict)

    if not os.path.exists(FIREBASE_CREDENTIALS_PATH):
        raise FileNotFoundError(
            f"Firebase credentials file not found: '{FIREBASE_CREDENTIALS_PATH}'"
        )
    logger.info("Firebase credentials loaded from file: %s", FIREBASE_CREDENTIALS_PATH)
    return credentials.Certificate(FIREBASE_CREDENTIALS_PATH)


# ---------------------------------------------------------------------------
# Initialisation
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Startup validation + write test
# ---------------------------------------------------------------------------

def validate_connection() -> bool:
    print("─" * 50)
    print("[Firebase] Validating credentials…")
    try:
        db = get_db()
        print("[Firebase] SDK initialised ✅")
    except Exception:
        print("[Firebase] ❌ SDK initialisation FAILED:")
        traceback.print_exc()
        print("─" * 50)
        return False

    print("[Firebase] Testing Firestore WRITE access…")
    try:
        db.collection(META_COLLECTION).document("startup_check").set({
            "status": "ok",
            "checkedAt": datetime.utcnow().isoformat(),
        })
        print("[Firebase] Write test ✅")
    except Exception:
        print("[Firebase] ❌ Firestore WRITE FAILED:")
        traceback.print_exc()
        print("─" * 50)
        return False

    print("[Firebase] Testing Firestore READ access…")
    try:
        snap = db.collection(META_COLLECTION).document("startup_check").get()
        assert snap.exists
        print("[Firebase] Read test ✅")
    except Exception:
        print("[Firebase] ❌ Firestore READ FAILED:")
        traceback.print_exc()
        print("─" * 50)
        return False

    print("[Firebase] Loading admins…")
    try:
        admins = list(db.collection(ADMINS_COLLECTION).stream())
        print(f"[Firebase] Admins loaded ✅  ({len(admins)} found)")
    except Exception:
        print("[Firebase] ⚠️  Could not load admins (non-fatal):")
        traceback.print_exc()

    print("[Firebase] Firebase connected successfully ✅")
    print("─" * 50)
    return True


# ---------------------------------------------------------------------------
# Async helper
# ---------------------------------------------------------------------------

async def _run(func, *args, **kwargs):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, partial(func, *args, **kwargs))


# ---------------------------------------------------------------------------
# Auto-increment counter
# ---------------------------------------------------------------------------

def _next_worker_id(db: firestore.Client) -> int:
    meta_ref = db.collection(META_COLLECTION).document(COUNTERS_DOC)

    @firestore.transactional
    def _increment(transaction):
        snap = meta_ref.get(transaction=transaction)
        current = snap.get("workersCount") if snap.exists else 0
        new_id = current + 1
        transaction.set(meta_ref, {"workersCount": new_id}, merge=True)
        return new_id

    return _increment(db.transaction())


# ---------------------------------------------------------------------------
# Admins — checks BOTH telegramId AND userRole == "admin"
# ---------------------------------------------------------------------------

async def get_all_admins() -> list[dict]:
    db = get_db()

    def _fetch():
        docs = list(db.collection(ADMINS_COLLECTION).stream())
        logger.debug("get_all_admins: %d documents", len(docs))
        return [d.to_dict() for d in docs]

    return await _run(_fetch)


async def add_admin(telegram_id: int, name: str) -> None:
    db = get_db()

    def _add():
        db.collection(ADMINS_COLLECTION).document(str(telegram_id)).set(
            {"telegramId": telegram_id, "name": name, "userRole": "admin"}
        )
        logger.info("add_admin: telegram_id=%s name=%s", telegram_id, name)

    await _run(_add)


async def is_admin(telegram_id: int) -> bool:
    """
    Stream all documents from the Admins collection and return True only when:
      • data["telegramId"] matches (compared as strings to be safe)
      • data["userRole"] == "admin"
    Never raises — returns False on any Firebase error.
    """
    try:
        db = get_db()

        def _check():
            docs = list(db.collection(ADMINS_COLLECTION).stream())
            logger.info(
                "[AdminCheck] Checking user_id=%s against %d admin documents",
                telegram_id,
                len(docs),
            )
            for doc in docs:
                data = doc.to_dict()
                stored_id = data.get("telegramId") or data.get("telegram_id")
                role = data.get("userRole", "")
                id_match = str(stored_id) == str(telegram_id)
                role_match = role == "admin"

                logger.info(
                    "[AdminCheck] doc_id=%s  telegramId=%s  userRole=%r  "
                    "id_match=%s  role_match=%s",
                    doc.id, stored_id, role, id_match, role_match,
                )

                if id_match and role_match:
                    logger.info(
                        "[AdminCheck] ✅ GRANTED — user_id=%s matched admin doc_id=%s",
                        telegram_id, doc.id,
                    )
                    return True

            logger.info("[AdminCheck] ❌ DENIED — user_id=%s not found or not admin", telegram_id)
            return False

        return await _run(_check)

    except Exception as e:
        logger.error("[AdminCheck] Firebase error for user_id=%s: %s", telegram_id, e, exc_info=True)
        return False


# ---------------------------------------------------------------------------
# Workers
# ---------------------------------------------------------------------------

async def save_worker(data: dict) -> int:
    db = get_db()

    def _save():
        try:
            worker_id = _next_worker_id(db)
            logger.info("save_worker: next worker_id=%d", worker_id)
            doc = {
                "workerId": worker_id,
                "fullName": data["fullName"],
                "age": data["age"],
                "phone": data["phone"],
                "comment": data.get("comment", ""),
                "telegramUserId": data["telegramUserId"],
                "status": "open",
                "createdAt": datetime.utcnow().isoformat(),
            }
            db.collection(WORKERS_COLLECTION).document(str(worker_id)).set(doc)
            logger.info(
                "save_worker: ✅ Workers/%d written — fullName=%r",
                worker_id, data["fullName"],
            )
            return worker_id
        except Exception as e:
            logger.error("FIREBASE ERROR in save_worker: %s", e)
            traceback.print_exc()
            raise

    return await _run(_save)


async def get_worker(worker_id: int) -> dict | None:
    db = get_db()

    def _get():
        doc = db.collection(WORKERS_COLLECTION).document(str(worker_id)).get()
        result = doc.to_dict() if doc.exists else None
        logger.debug("get_worker(%d) → %s", worker_id, "found" if result else "not found")
        return result

    return await _run(_get)


async def get_all_workers() -> list[dict]:
    db = get_db()

    def _fetch():
        docs = list(
            db.collection(WORKERS_COLLECTION)
            .order_by("workerId", direction=firestore.Query.DESCENDING)
            .stream()
        )
        logger.debug("get_all_workers: %d documents", len(docs))
        return [d.to_dict() for d in docs]

    return await _run(_fetch)


async def update_worker_status(worker_id: int, status: str) -> None:
    db = get_db()

    def _update():
        db.collection(WORKERS_COLLECTION).document(str(worker_id)).update({"status": status})
        logger.info("update_worker_status: Workers/%d → status=%s", worker_id, status)

    await _run(_update)
