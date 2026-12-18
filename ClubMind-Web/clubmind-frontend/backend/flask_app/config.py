"""Environment-backed configuration shared by Flask modules."""
import os
from secrets import token_hex
from pathlib import Path

from dotenv import load_dotenv

# config.py is in backend/flask_app; parents[1] is the backend directory.
BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or token_hex(32)
    APP_NAME = os.getenv("APP_NAME", "ClubMind AI API")
    DATABASE_PATH = os.getenv(
        "DATABASE_PATH",
        str(BACKEND_DIR / "data" / "clubmind.db"),
    )
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
    LLM_API_KEY = os.getenv("LLM_API_KEY", "")
    LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
    LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "45"))
    FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
    FLASK_PORT = int(os.getenv("FLASK_PORT", "8000"))
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    ]
