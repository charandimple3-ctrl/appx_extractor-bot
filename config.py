import os

# Environment variables se credentials load honge (hardcoded leaked keys hata di gayi hain)
# Render / Railway par Variables tab mein set karein, ya local par .env file banayein.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

API_ID = int(os.environ.get("API_ID", "0").strip() or "0")
API_HASH = os.environ.get("API_HASH", "").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()

# Comma-separated Telegram User IDs (e.g. "123456789,987654321")
# Khali chhodein to sabko allow hoga; warna sirf listed IDs ko.
_raw_auth = os.environ.get("AUTH_USERS", "").strip()
AUTH_USERS = [int(x.strip()) for x in _raw_auth.split(",") if x.strip().isdigit()]

# Optional: Render/Railway self-ping ke liye apna deployed URL daalein
APP_URL = os.environ.get("APP_URL", "").strip().rstrip("/")
PORT = int(os.environ.get("PORT", "8080"))

# Concurrency & retry tuning (Free-tier RAM safe)
MAX_CONCURRENCY = int(os.environ.get("MAX_CONCURRENCY", "15"))
REQUEST_TIMEOUT = int(os.environ.get("REQUEST_TIMEOUT", "20"))
APPX_APIS_FILE = os.environ.get("APPX_APIS_FILE", "appxapis.json")

if not API_ID:
    raise ValueError("Missing API_ID! Environment variable mein API_ID set karein.")
if not API_HASH:
    raise ValueError("Missing API_HASH! Environment variable mein API_HASH set karein.")
if not BOT_TOKEN:
    raise ValueError("Missing BOT_TOKEN! Environment variable mein BOT_TOKEN set karein.")
