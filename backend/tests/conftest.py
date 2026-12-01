import os
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend/ is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import Base, get_db  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed_service import seed_service  # noqa: E402


@pytest.fixture()
def test_db(tmp_path):
    db_file = tmp_path / "test_procureflow.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    # Isolate uploads and generated POs per test run
    settings.UPLOAD_DIR = str(tmp_path / "uploads")
    settings.PO_DIR = str(tmp_path / "generated_pos")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(settings.PO_DIR, exist_ok=True)

    db = TestingSessionLocal()
    seed_service.ensure_base_entities(db)

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    yield db
    app.dependency_overrides.clear()
    db.close()
    engine.dispose()


@pytest.fixture()
def client(test_db):
    with TestClient(app) as c:
        yield c
