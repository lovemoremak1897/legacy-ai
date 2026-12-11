import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.nexus.router import router


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_approval_endpoint_rejects_missing_api_key(
    client, monkeypatch
):
    monkeypatch.setenv("NEXUS_API_KEY", "test-api-key")
    monkeypatch.setenv("NEXUS_OWNER_API_KEY", "test-owner-key")

    response = client.post(
        "/api/v1/nexus/approvals/1/review",
        json={"decision": "approved"},
    )

    assert response.status_code == 401


def test_general_api_key_alone_cannot_approve(
    client, monkeypatch
):
    monkeypatch.setenv("NEXUS_API_KEY", "test-api-key")
    monkeypatch.setenv("NEXUS_OWNER_API_KEY", "test-owner-key")

    response = client.post(
        "/api/v1/nexus/approvals/1/review",
        headers={
            "X-NEXUS-API-Key": "test-api-key",
        },
        json={"decision": "approved"},
    )

    assert response.status_code == 403


def test_wrong_owner_key_cannot_approve(
    client, monkeypatch
):
    monkeypatch.setenv("NEXUS_API_KEY", "test-api-key")
    monkeypatch.setenv("NEXUS_OWNER_API_KEY", "test-owner-key")

    response = client.post(
        "/api/v1/nexus/approvals/1/review",
        headers={
            "X-NEXUS-API-Key": "test-api-key",
            "X-NEXUS-Owner-Key": "wrong-owner-key",
        },
        json={"decision": "approved"},
    )

    assert response.status_code == 403


def test_missing_owner_configuration_returns_503(
    client, monkeypatch
):
    monkeypatch.setenv("NEXUS_API_KEY", "test-api-key")
    monkeypatch.delenv("NEXUS_OWNER_API_KEY", raising=False)

    response = client.post(
        "/api/v1/nexus/approvals/1/review",
        headers={
            "X-NEXUS-API-Key": "test-api-key",
        },
        json={"decision": "approved"},
    )

    assert response.status_code == 503
