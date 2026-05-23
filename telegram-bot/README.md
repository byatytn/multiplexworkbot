# 🎬 Multiplex Cinema — Telegram Recruitment Bot

A production-ready Telegram bot for collecting and managing job applications for the Multiplex cinema network. Built with **aiogram 3**, **Firebase Firestore**, and **FSM**.

---

## Features

- Step-by-step application form with FSM
- Age and phone validation
- Optional comment with "Skip" button
- Firebase Firestore storage for applications and admins
- Instant admin notifications on every new application
- Admin command `/applications` to browse all candidates
- Inline keyboard navigation — drill into any application by ID
- Clean architecture: handlers / keyboards / states / services
- Deploys to Railway or Replit with zero changes

---

## Project Structure

```
telegram-bot/
├── bot.py                  # Entry point
├── config.py               # Env-var loading
├── firebase.py             # Firestore client + async helpers
├── requirements.txt
├── .env.example
├── handlers/
│   ├── __init__.py
│   ├── start.py            # /start command
│   ├── application.py      # Full application FSM flow
│   └── admin.py            # Admin commands & callbacks
├── keyboards/
│   ├── __init__.py
│   └── main.py             # All InlineKeyboardMarkup builders
├── states/
│   ├── __init__.py
│   └── application.py      # FSM StatesGroup
└── services/
    ├── __init__.py
    ├── application_service.py  # Save application to Firestore
    └── admin_service.py        # Notify admins via bot
```

---

## Quick Start

### 1. Clone and install dependencies

```bash
cd telegram-bot
pip install -r requirements.txt
```

### 2. Create a Telegram Bot

1. Open Telegram and search for **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy the **bot token**

### 3. Set up Firebase

1. Go to [Firebase Console](https://console.firebase.google.com/) and create a project
2. Enable **Firestore Database** (start in test mode for development)
3. Go to **Project Settings → Service Accounts**
4. Click **Generate new private key** and save the JSON file as `firebase_credentials.json` in this directory

#### Firestore data structure

```
admins/
  {telegram_id}/
    telegram_id: 123456789        # your Telegram user ID
    name: "Admin Name"

applications/
  {auto_id}/
    application_id: "abc123..."
    full_name: "Ivan Petrenko"
    age: 19
    phone: "+380XXXXXXXXX"
    comment: "I love cinema"
    telegram_user_id: 987654321
    created_at: "2024-01-15T10:30:00"
```

**Add yourself as admin:** In the Firebase Console, go to Firestore → `admins` collection → Add document with your Telegram user ID as the document ID, and fields `telegram_id` (number) and `name` (string).

### 4. Configure environment variables

```bash
cp .env.example .env
# Edit .env and fill in BOT_TOKEN and FIREBASE_CREDENTIALS_PATH
```

### 5. Run the bot

```bash
python bot.py
```

---

## Deployment

### Railway

1. Create a new Railway project and connect your repo
2. Set these environment variables in Railway's dashboard:
   - `BOT_TOKEN` — your Telegram bot token
   - `FIREBASE_CREDENTIALS_JSON` — paste the **entire contents** of your `firebase_credentials.json` as a single value
3. Set the start command to: `python bot.py`
4. Deploy

### Replit

1. Upload the project files
2. Go to **Secrets** and add:
   - `BOT_TOKEN`
   - `FIREBASE_CREDENTIALS_JSON` (full JSON content)
3. Set the run command to `python telegram-bot/bot.py`
4. Click **Run**

---

## Admin Commands

| Command | Description |
|---|---|
| `/start` | Show the welcome message with Apply button |
| `/applications` | List all submitted applications (inline buttons) |

---

## Bot Flow

```
/start
  └─► Welcome message + [🎬 Apply for a Job] button
        └─► Enter Full Name
              └─► Enter Age (validated: must be a number, 16–80)
                    └─► Enter Phone Number (cannot be empty)
                          └─► Enter Comment  [⏭ Skip]
                                └─► ✅ "Thank you! Your application has been sent 🎬"
                                      └─► All admins receive instant notification
```

---

## Environment Variables Reference

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | ✅ | Telegram bot token from @BotFather |
| `FIREBASE_CREDENTIALS_PATH` | One of these | Path to local JSON key file |
| `FIREBASE_CREDENTIALS_JSON` | One of these | Full JSON content (for cloud deployment) |
