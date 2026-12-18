import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import models


@pytest.fixture
def tmp_db_with_data(tmp_path: Path) -> Path:
    path = tmp_path / "src.db"
    engine = create_engine(f"sqlite:///{path}")
    models.Base.metadata.create_all(engine)
    engine.dispose()
    with Session(create_engine(f"sqlite:///{path}")) as s:
        s.add_all(
            [
                models.User(
                    tg_id=1,
                    username="alice",
                    first_name="Alice",
                    current_streak=10,
                    current_prayer_streak=3,
                ),
                models.User(
                    tg_id=2,
                    username="bob",
                    first_name="Bob",
                    current_streak=7,
                    current_prayer_streak=1,
                ),
                models.Bookmark(user_id=1, abbrev="gen", chapter=1, verse=1, note="private note"),
                models.Bookmark(user_id=1, abbrev="gen", chapter=1, verse=2),
                models.Bookmark(user_id=2, abbrev="exo", chapter=2, verse=3),
                models.PlanProgress(user_id=1, plan_id="p1", status="active"),
                models.PlanProgress(user_id=2, plan_id="p2", status="completed"),
                models.Donation(
                    user_id=1,
                    username="alice",
                    first_name="Alice",
                    amount=100,
                    telegram_payment_charge_id="c1",
                ),
                models.Donation(
                    user_id=2,
                    username="bob",
                    first_name="Bob",
                    amount=150,
                    telegram_payment_charge_id="c2",
                ),
                models.Feedback(
                    user_id=1,
                    username="alice",
                    first_name="Alice",
                    lang="uk",
                    kind="idea",
                    text="secret idea",
                ),
                models.AIRequest(
                    user_id=1, request_text="my sin", response_text="my answer", lang="uk"
                ),
            ]
        )
        s.commit()
        s.bind.dispose()
    sqlite3.connect(path).close()
    return path
