from contextlib import contextmanager

from fastapi.testclient import TestClient

from backend.api import dependencies
from backend.main import app


def test_health_and_lifespan(monkeypatch):
    events = []
    fake_services = object()

    @contextmanager
    def fake_create_services():
        events.append("startup")

        try:
            yield fake_services
        finally:
            events.append("shutdown")

    monkeypatch.setattr(
        dependencies,
        "create_services",
        fake_create_services,
    )

    with TestClient(app) as client:
        assert app.state.services is fake_services

        response = client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

        assert client.get("/docs").status_code == 200

    assert events == ["startup", "shutdown"]
    assert not hasattr(app.state, "services")