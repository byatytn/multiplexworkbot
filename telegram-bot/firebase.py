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
# Credentials builder — clear error messages for every failure mode
# ---------------------------------------------------------------------------

def _build_credentials() -> credentials.Certificate:
    """
    Build Firebase credentials from env var (JSON string) or file path.
    Prints the full problematic JSON snippet so the user can see exactly what
    was stored in the secret.
    """
    creds_json = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()

    if creds_json:
        logger.debug("FIREBASE_CREDENTIALS_JSON length: %d chars", len(creds_json))

        # ── Parse JSON ────────────────────────────────────────────────────
        try:
            cred_dict = json.loads(creds_json)
        except json.JSONDecodeError as e:
            snippet = creds_json[:120].replace("\n", "\\n")
            raise ValueError(
                f"FIREBASE_CREDENTIALS_JSON is not valid JSON.\n"
                f"JSON error: {e}\n"
                f"First 120 chars stored: {snippet!r}\n\n"
                "Fix: paste the full, unmodified contents of the service account "
                "key file (downloaded from Firebase Console → Project Settings → "
                "Service Accounts → Generate new private key)."
            ) from e

        # ── Validate type field ───────────────────────────────────────────
        actual_type = cred_dict.get("type", "<missing>")
        if actual_type != "service_account":
            raise ValueError(
                f'FIREBASE_CREDENTIALS_JSON has "type": "{actual_type}" '
                f'but must be "service_account".\n\n'
                "Fix steps:\n"
                "  1. Firebase Console → Project Settings → Service Accounts\n"
                "  2. Click 'Generate new private key' → Generate key\n"
                "  3. Open the downloaded .json file in a text editor\n"
                "  4. Select ALL (Ctrl+A) → Copy (Ctrl+C)\n"
                "  5. Paste into Replit Secrets → FIREBASE_CREDENTIALS_JSON\n"
                "  The JSON must start with: {\"type\": \"service_account\", ...}"
            )

        # ── Check required fields ─────────────────────────────────────────
        required = ["project_id", "private_key", "client_email"]
        missing = [f for f in required if not cred_dict.get(f)]
        if missing:
            raise ValueError(
                f"FIREBASE_CREDENTIALS_JSON is missing required fields: {missing}\n"
                "Make sure you copied the complete file without truncation."
            )

        logger.info(
            "Firebase credentials loaded from env var — "
            "project_id=%s  client_email=%s",
            cred_dict.get("project_id"),
            cred_dict.get("client_email"),
        )
        return credentials.Certificate(cred_dict)

    # ── Fall back to a file on disk (local dev) ───────────────────────────
    if not os.path.exists(FIREBASE_CREDENTIALS_PATH):
        raise FileNotFoundError(
            f"Firebase credentials file not found: '{FIREBASE_CREDENTIALS_PATH}'\n"
            "Either set the FIREBASE_CREDENTIALS_JSON environment variable or "
            "place your service account key file at the path above."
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

    logger.debug("Initialising Firebase Admin SDK…")
    cred = _build_credentials()

    if not firebase_admin._apps:
        firebase_admin.initialize_app(cred)
        logger.debug("firebase_admin.initialize_app() called.")
    else:
        logger.debug("Firebase app already initialised — reusing.")

    _db = firestore.client()
    logger.debug("Firestore client created.")
    return _db


def get_db() -> firestore.Client:
    return _init_firebase()


# ---------------------------------------------------------------------------
# Startup write-test — verifies credentials AND Firestore write access
# ---------------------------------------------------------------------------

def validate_connection() -> bool:
    """
    Eagerly validate Firebase credentials and Firestore write access.
    Writes a test document to _meta/startup_check and reads it back.
    Returns True on success, False on any failure.
    """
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

    # ── Write test ────────────────────────────────────────────────────────
    print("[Firebase] Testing Firestore WRITE access…")
    try:
        test_ref = db.collection(META_COLLECTION).document("startup_check")
        test_ref.set({
            "status": "ok",
            "checkedAt": datetime.utcnow().isoformat(),
        })
        print("[Firebase] Write test ✅")
    except Exception:
        print("[Firebase] ❌ Firestore WRITE test FAILED:")
        traceback.print_exc()
        print(
            "\nPossible causes:\n"
            "  • Firestore not enabled in the Firebase project\n"
            "  • Firestore security rules blocking writes\n"
            "  • Wrong project_id in the service account key\n"
            "\nTemporary fix — set Firestore rules to (test mode):\n"
            "  allow read, write: if true;\n"
        )
        print("─" * 50)
        return False

    # ── Read-back test ────────────────────────────────────────────────────
    print("[Firebase] Testing Firestore READ access…")
    try:
        snap = test_ref.get()
        assert snap.exists, "Startup check document not found after write"
        print("[Firebase] Read test ✅")
    except Exception:
        print("[Firebase] ❌ Firestore READ test FAILED:")
        traceback.print_exc()
        print("─" * 50)
        return False

    # ── Load admins ───────────────────────────────────────────────────────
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
    """Run a blocking Firestore call in a thread-pool executor."""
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

    transaction = db.transaction()
    return _increment(transaction)


# ---------------------------------------------------------------------------
# Admins
# ---------------------------------------------------------------------------

async def get_all_admins() -> list[dict]:
    db = get_db()

    def _fetch():
        docs = list(db.collection(ADMINS_COLLECTION).stream())
        logger.debug("get_all_admins: fetched %d documents", len(docs))
        return [d.to_dict() for d in docs]

    return await _run(_fetch)


async def add_admin(telegram_id: int, name: str) -> None:
    db = get_db()

    def _add():
        db.collection(ADMINS_COLLECTION).document(str(telegram_id)).set(
            {"telegramId": telegram_id, "name": name}
        )
        logger.info("add_admin: added admin telegram_id=%s name=%s", telegram_id, name)

    await _run(_add)


async def is_admin(telegram_id: int) -> bool:
    """Returns True if the user is a registered admin. Never raises."""
    try:
        db = get_db()

        def _check():
            doc = db.collection(ADMINS_COLLECTION).document(str(telegram_id)).get()
            result = doc.exists
            logger.debug("is_admin(%s) → %s", telegram_id, result)
            return result

        return await _run(_check)
    except Exception as e:
        logger.error("is_admin check failed for %s: %s", telegram_id, e)
        return False


# ---------------------------------------------------------------------------
# Workers
# ---------------------------------------------------------------------------

async def save_worker(data: dict) -> int:
    """
    Save a new job application with an auto-incremented numeric ID.
    Returns the worker ID on success. Raises on any Firestore error.
    """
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
                "save_worker: document written to Workers/%d — fullName=%r phone=%r",
                worker_id,
                data["fullName"],
                data["phone"],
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
        logger.debug("get_all_workers: fetched %d documents", len(docs))
        return [d.to_dict() for d in docs]

    return await _run(_fetch)


async def update_worker_status(worker_id: int, status: str) -> None:
    db = get_db()

    def _update():
        db.collection(WORKERS_COLLECTION).document(str(worker_id)).update(
            {"status": status}
        )
        logger.info("update_worker_status: Workers/%d → status=%s", worker_id, status)

    await _run(_update)
