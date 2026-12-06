import pytest
from sqlalchemy import create_engine
from fastapi.testclient import TestClient

from app.db import Base, Budget, Lease, Session
from app.main import app


@pytest.fixture(autouse=True)
def database(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db", connect_args={"check_same_thread": False, "timeout": 30})
    Base.metadata.create_all(engine)
    Session.configure(bind=engine)
    with Session.begin() as s:
        s.add(Budget(id=1, spent=0, reserved=0, blocked=0, version=0))
        s.add(Lease(id="worker", expires=0))
    yield engine
    engine.dispose()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def post(client):
    token = client.get("/api/session").json()["data"]["token"]

    def send(path, body, ws="personal"):
        return client.post("/api/" + path + "?workspace=" + ws, json=body, headers={"x-pulse-token": token})

    return send
