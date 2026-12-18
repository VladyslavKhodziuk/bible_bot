from pathlib import Path

from database import engine
from tests.conftest import TEST_DATA_DIR


def test_engine_uses_temp_database():
    assert Path(str(engine.url.database)).resolve().is_relative_to(TEST_DATA_DIR)
