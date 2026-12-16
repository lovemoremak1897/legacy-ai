
import asyncio
import pytest
from fastapi import HTTPException

from app.nexus.security import require_nexus_api_key


def test_missing_server_key_returns_503(monkeypatch):
    monkeypatch.delenv("NEXUS_API_KEY", raising=False)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            require_nexus_api_key(x_nexus_api_key="test-key")
        )

    assert exc.value.status_code == 503


def test_missing_client_key_returns_401(monkeypatch):
    monkeypatch.setenv("NEXUS_API_KEY", "correct-test-key")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            require_nexus_api_key(x_nexus_api_key=None)
        )

    assert exc.value.status_code == 401


def test_wrong_client_key_returns_401(monkeypatch):
    monkeypatch.setenv("NEXUS_API_KEY", "correct-test-key")

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            require_nexus_api_key(x_nexus_api_key="wrong-key")
        )

    assert exc.value.status_code == 401


def test_correct_client_key_is_accepted(monkeypatch):
    monkeypatch.setenv("NEXUS_API_KEY", "correct-test-key")

    result = asyncio.run(
        require_nexus_api_key(x_nexus_api_key="correct-test-key")
    )

    assert result is True
