
import os
import secrets

from fastapi import Header, HTTPException, status


async def require_nexus_api_key(
    x_nexus_api_key: str | None = Header(default=None),
):
    """
    Protect VELTRIC NEXUS endpoints with an API key.
    Configure NEXUS_API_KEY in the deployment environment.
    """
    expected_key = os.getenv("NEXUS_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="NEXUS security is not configured.",
        )

    if not x_nexus_api_key or not secrets.compare_digest(
        x_nexus_api_key, expected_key
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing NEXUS API key.",
        )

    return True
