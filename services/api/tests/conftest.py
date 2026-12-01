import os
import sys
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = API_DIR.parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture(scope="session")
def test_env_paths():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        db_file = tmp_path / "test_ajm.sqlite"
        storage_dir = tmp_path / "storage"
        storage_dir.mkdir(parents=True, exist_ok=True)
        os.environ["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
        os.environ["STORAGE_BACKEND"] = "local"
        os.environ["LOCAL_STORAGE_PATH"] = str(storage_dir)
        os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
        os.environ["AI_PROVIDER"] = "local_dev"
        os.environ["APP_ENV"] = "test"
        os.environ["JWT_SECRET_KEY"] = "test-secret-key-at-least-32-bytes-long-12345"
        os.environ["RATE_LIMIT_LOGIN_PER_MINUTE"] = "100"

        from app.core.config import get_settings
        from app.core.database import reconfigure_database

        get_settings.cache_clear()
        reconfigure_database(os.environ["DATABASE_URL"])
        yield {"db_file": db_file, "storage_dir": storage_dir}
        from app.core.database import engine

        engine.dispose()


@pytest.fixture(scope="session")
def client(test_env_paths):
    alembic_cfg = Config(str(API_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(alembic_cfg, "head")

    from app.main import app

    with TestClient(app) as tc:
        yield tc


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    from app.core.rate_limit import rate_limiter

    rate_limiter.reset()
