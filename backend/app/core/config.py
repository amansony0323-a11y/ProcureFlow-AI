import os
from pathlib import Path
from typing import Dict
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


class Settings(BaseSettings):
    PROJECT_NAME: str = "ProcureFlow AI"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Database (SQLite locally, PostgreSQL / Supabase in production)
    DATABASE_URL: str = _normalize_db_url(
        os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'procureflow.db'}")
    )

    # Gemini AI configuration (never exposed to frontend)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    # CORS origins (comma-separated)
    CORS_ORIGINS: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
    )

    # Storage paths
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")
    PO_DIR: str = str(BASE_DIR / "generated_pos")

    # Security / Upload limits
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: list[str] = [".pdf", ".txt", ".docx"]

    # Procurement Policy Thresholds (configurable at runtime via PolicyConfig)
    APPROVAL_THRESHOLD_MANAGER: float = 50000.0
    APPROVAL_THRESHOLD_ADMIN: float = 200000.0
    DEPARTMENT_BUDGETS: Dict[str, float] = {
        "Engineering": 1000000.0,
        "IT": 800000.0,
        "Operations": 600000.0,
        "Marketing": 400000.0,
        "Human Resources": 250000.0,
        "Sales": 500000.0,
        "Facilities": 350000.0,
        "General": 300000.0,
    }
    SUSPICIOUS_PRICE_DEVIATION_HIGH: float = 0.50
    SUSPICIOUS_PRICE_DEVIATION_LOW: float = 0.60
    DUPLICATE_ACTION: str = "FLAG"  # FLAG or BLOCK
    MAX_VENDOR_RETRIES: int = 3
    RETRY_DELAY_SECONDS: float = 0.15

    # Baseline comparison metrics (labeled estimate)
    MANUAL_PROCESSING_TIME_HOURS: float = 4.5

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.PO_DIR, exist_ok=True)
