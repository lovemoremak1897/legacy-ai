import asyncio
import pytest

from fastapi import HTTPException

from app.nexus.security import (
    require_nexus_api_key,
    require_nexus_owner_key,
)


# GENERAL NEXUS API KEY TESTS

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


# OWNER AUTHORISATION TESTS

def test_missing_owner_server_key_returns_503(monkeypatch):
    monkeypatch.delenv("NEXUS_OWNER_API_KEY", raising=False)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            require_nexus_owner_key(
                x_nexus_owner_key="test-owner-key"
            )
        )

    assert exc.value.status_code == 503


def test_missing_owner_client_key_returns_403(monkeypatch):
    monkeypatch.setenv(
        "NEXUS_OWNER_API_KEY",
        "correct-owner-test-key"
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            require_nexus_owner_key(
                x_nexus_owner_key=None
            )
        )

    assert exc.value.status_code == 403


def test_wrong_owner_key_returns_403(monkeypatch):
    monkeypatch.setenv(
        "NEXUS_OWNER_API_KEY",
        "correct-owner-test-key"
    )

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            require_nexus_owner_key(
                x_nexus_owner_key="wrong-owner-key"
            )
        )

    assert exc.value.status_code == 403


def test_correct_owner_key_is_accepted(monkeypatch):
    monkeypatch.setenv(
        "NEXUS_OWNER_API_KEY",
        "correct-owner-test-key"
    )

    result = asyncio.run(
        require_nexus_owner_key(
            x_nexus_owner_key="correct-owner-test-key"
        )
    )

    assert result is True
