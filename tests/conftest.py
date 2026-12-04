import os
import tempfile

_fd, _path = tempfile.mkstemp(suffix=".db")
os.close(_fd)

os.environ["DATABASE_URL"] = f"sqlite:///{_path}"
os.environ["DRY_RUN"] = "1"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import Base, get_engine  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(get_engine())
    Base.metadata.create_all(get_engine())
    yield


@pytest.fixture
def session() -> Session:
    with Session(get_engine()) as session:
        yield session


def payload(**overrides):
    data = {
        "application_id": "app-1",
        "full_name": "Иван Иванов",
        "email": "ivan@example.com",
        "phone": "+79991234567",
        "telegram": "@ivan_test",
        "faculty": "ВМК",
        "course": 2,
        "direction": "web",
        "motivation": "Хочу делать сайты и учиться работать в команде.",
    }
    data.update(overrides)
    return data
