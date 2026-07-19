import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set. Create a .env file with BOT_TOKEN=...")

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "billnest.db"
