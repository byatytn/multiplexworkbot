import os
from dotenv import load_dotenv

load_dotenv()

# Telegram Bot Token
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

# Firebase credentials path or JSON string
FIREBASE_CREDENTIALS_PATH: str = os.getenv("FIREBASE_CREDENTIALS_PATH", "firebase_credentials.json")

# Firestore collection names
ADMINS_COLLECTION: str = "admins"
APPLICATIONS_COLLECTION: str = "applications"

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN is not set in environment variables")
