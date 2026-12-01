"""Standalone seed script for ProcureFlow AI hackathon scenarios."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import Base, engine, SessionLocal  # noqa: E402
from app.services.seed_service import seed_service  # noqa: E402


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        result = seed_service.seed_all_hackathon_scenarios(db, force=False)
        print(result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
