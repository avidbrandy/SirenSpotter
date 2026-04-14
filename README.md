# Siren Spotter

A real-time Telegram notification bot that monitors Seattle Fire Department (SFD) dispatch data and alerts users when a fire or emergency unit is responding to or near a registered address.

Users interact with the bot via private Telegram messages to register addresses. When the SFD dispatches a Code Red unit to any location within roughly one city block of a registered address, the bot sends an immediate alert with the incident type, unit ETAs pulled from the Google Maps Directions API, and a live map pin.

---

## How It Works

**Spotter loop (`spotter.py`)** polls the [SFD Live](https://sfdlive.com) public API every 20 seconds for active incidents. It filters to Code Red responses (lights and sirens only — Code Yellow non-emergencies are ignored) and checks each incident's coordinates against all active user alerts using a simple lat/lon bounding box (~1 city block radius). On a match, it fires a Telegram message to the registered user with:

- Incident address and type
- Number of units dispatched
- Per-unit ETA from their station, via Google Maps Directions API
- A Telegram location pin for the incident
- A link to the live SFD incident tracker

**Telegram bot (`sirenbot.py`)** runs in parallel using `python-telegram-bot` and handles user commands:

| Command | Description |
|---|---|
| `/addsiren <address>` | Register an address to watch (up to 10 per user) |
| `/removesiren <address>` | Remove a registered alert |
| `/mysirens` | List all active alerts |
| `/help` | Show available commands |
| `/feedback <message>` | Send feedback |

Address input is geocoded via the Google Maps Geocoding API and cached in PostgreSQL to avoid redundant API calls. The bot stores all user interactions in a `Message` log for debugging and audit purposes.

**Incident database** — every SFD incident retrieved from the API is persisted to PostgreSQL with full metadata: address, type, lat/lon, alarm level, building info (zoning, sq footage, year built, sprinklers, elevators), unit assignments, and response mode. This builds a running archive of Seattle fire incidents over time.

---

## Tech Stack

- **Python 3** / **Django 4**
- **PostgreSQL**
- **python-telegram-bot** (v20+, async)
- **Google Maps APIs** — Geocoding (address → coordinates) and Directions (unit ETAs)
- **sfdlive.com** — unofficial SFD incident feed (public JSON API)

---

## Setup

### 1. Clone and install

```bash
git clone https://github.com/yourusername/sirenspotter.git
cd sirenspotter
pip install -r requirements.txt
```

### 2. Configure

```bash
cp sirenspotter/config.ini.template sirenspotter/config.ini
```

Edit `sirenspotter/config.ini` with your credentials:

```ini
[app]
debug = False
use_sqlite_db = False

[database]
password = your_db_password
user = your_db_user
host = localhost
port = 5432
db_name = sirenspotter

[sirenbot]
token = your_telegram_bot_token
map_api = your_google_maps_api_key
```

To get a Telegram bot token, message [@BotFather](https://t.me/BotFather) on Telegram and use `/newbot`.

The Google Maps API key needs the **Geocoding API** and **Directions API** enabled in [Google Cloud Console](https://console.cloud.google.com/).

> **Note:** `config.ini` is listed in `.gitignore` and should never be committed.

### 3. Run migrations

```bash
cd sirenspotter
python manage.py migrate
```

### 4. Create a bot user record

Before running, you need a `User` record in the database for the bot's own Telegram account (used for logging):

```bash
python manage.py shell
>>> from sirenspotter.models import User
>>> User.objects.create(_id=YOUR_BOT_CHAT_ID, username='your_bot_name', is_bot=True)
```

Replace `YOUR_BOT_CHAT_ID` with the numeric ID of your bot account.

### 5. Run

The spotter and bot run as two separate processes:

```bash
# Terminal 1 — polling loop
python sirenspotter/spotter.py

# Terminal 2 — Telegram bot
python sirenspotter/sirenbot.py
```

Logs are written to `logs/sirenbot.log`.

---

## Data Model

**`Incident`** — a single SFD (or SPD) dispatch event. Stores coordinates, incident number, alarm level, full building metadata for the address, all units dispatched, and real-time unit status.

**`Alert`** — a user-defined watch on a `Location`. Active alerts are checked on every polling cycle.

**`Location`** — a geocoded address with coordinates, place ID, and address components. Cached to avoid re-geocoding the same address.

**`Unit`** — a fire apparatus (engine, ladder, rescue, etc.) linked to a `Station`. Created automatically when a new unit ID appears in dispatch data.

**`Station`** — a fire or police station with coordinates, used to calculate unit ETAs.

**`User`** — a Telegram user. Created automatically on first interaction with the bot.

**`Message`** — a log of every Telegram message the bot sends or receives.

---

## Notes

- The alert geofence is a bounding box of approximately ±0.0013° latitude by ±0.002° longitude, which works out to roughly one city block in Seattle.
- Only `response_mode == 'Code Red'` incidents trigger alerts. Code Yellow (non-emergency) responses are recorded to the database but do not notify users.
- The `policepointer` module (SPD scraper) is present but not active in the current version.
- The original version of this project was built to monitor a specific Seattle address and notify patrons of a local bar when the fire engine from the nearby SoDo station was en route past the building. It was later generalized to support arbitrary addresses and multiple users.

---

## License

MIT
