# Multiplex Cinema — Telegram Recruitment Bot

A production-ready Telegram bot that collects job applications for the Multiplex cinema network and notifies administrators via Telegram.

## Run & Operate

- `python telegram-bot/bot.py` — run the Telegram bot
- Required env vars: `BOT_TOKEN`, and one of `FIREBASE_CREDENTIALS_PATH` or `FIREBASE_CREDENTIALS_JSON`

## Stack

- Python 3.11+
- aiogram 3 (Telegram bot framework)
- Firebase Firestore (application + admin storage)
- FSM (aiogram MemoryStorage)
- python-dotenv

## Where things live

```
telegram-bot/
├── bot.py                      # Entry point
├── config.py                   # Env-var loading
├── firebase.py                 # Async Firestore helpers
├── requirements.txt
├── .env.example                # Copy → .env and fill in secrets
├── handlers/
│   ├── start.py                # /start command
│   ├── application.py          # FSM application flow
│   └── admin.py                # Admin commands & callbacks
├── keyboards/main.py           # All InlineKeyboardMarkup builders
├── states/application.py       # FSM StatesGroup (4 steps)
└── services/
    ├── application_service.py  # Save to Firestore
    └── admin_service.py        # Broadcast to admins
```

## Firestore Schema

**admins** collection:
- `telegram_id` (number), `name` (string)

**applications** collection:
- `application_id`, `full_name`, `age`, `phone`, `comment`, `telegram_user_id`, `created_at`

## Architecture decisions

- Firebase credentials can be supplied as a file path (local dev) or as a full JSON string via `FIREBASE_CREDENTIALS_JSON` (Railway/Replit secrets)
- All Firestore calls are wrapped in `asyncio.run_in_executor` so the async bot loop is never blocked
- FSM uses in-memory storage; swap for RedisStorage for persistence across restarts
- Admin notifications are fire-and-forget — one failed delivery does not block others
- Routers are registered in priority order: start → application → admin

## Product

Admins add themselves to the `admins` Firestore collection. Users start the bot, press "Apply for a Job", fill in 4 fields (name, age, phone, optional comment), and receive a confirmation. Every admin is instantly notified with full application details. Admins can browse all applications at any time via `/applications`.

## User preferences

_Populate as you build — explicit user instructions worth remembering across sessions._

## Gotchas

- Never commit `firebase_credentials.json` or `.env` — both are in `.gitignore`
- Add yourself as an admin in Firestore **before** testing notifications, otherwise `notify_admins` silently no-ops
- `FIREBASE_CREDENTIALS_JSON` takes priority over `FIREBASE_CREDENTIALS_PATH` if both are set

## Deployment

- **Railway**: set `BOT_TOKEN` + `FIREBASE_CREDENTIALS_JSON` as environment variables; `railway.toml` is preconfigured
- **Replit**: add both secrets in the Secrets panel; run command is `python telegram-bot/bot.py`

## Pointers

- See `telegram-bot/README.md` for full setup walkthrough
- See `telegram-bot/.env.example` for required environment variables
