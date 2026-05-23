import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

# Firebase credentials path or JSON string
FIREBASE_CREDENTIALS_PATH: str = os.getenv("FIREBASE_CREDENTIALS_PATH", "firebase_credentials.json")

# Firestore collection names (match exact names in Firebase)
ADMINS_COLLECTION: str = "Admins"
WORKERS_COLLECTION: str = "Workers"
META_COLLECTION: str = "_meta"          # stores auto-increment counters
COUNTERS_DOC: str = "counters"          # document inside _meta

# Pagination
PAGE_SIZE: int = 8

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in environment variables")
