import hmac
import os
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from firebase_admin import auth as firebase_auth


def get_auth_mode() -> str:
    return os.environ.get("UZHAVANAI_AUTH_MODE", "optional").strip().lower()


def verify_api_access(
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None)
):
    """
    Protect sensitive endpoints (motor commands, crop config, automation).

    Modes:
    - If UZHAVANAI_API_KEY is set or UZHAVANAI_REQUIRE_AUTH=true:
      Requires matching X-API-Key / Bearer token, or valid Firebase ID token
      when UZHAVANAI_AUTH_MODE=firebase.
    - In unconfigured local development (no key and UZHAVANAI_REQUIRE_AUTH!=true):
      Permits local requests while marking auth_mode='local-dev'.
    """
    configured_key = os.environ.get("UZHAVANAI_API_KEY", "").strip()
    require_auth = os.environ.get("UZHAVANAI_REQUIRE_AUTH", "").strip().lower() in (
        "1", "true", "yes"
    )
    auth_mode = get_auth_mode()

    bearer_token = None
    if authorization and authorization.lower().startswith("bearer "):
        bearer_token = authorization[7:].strip()

    supplied_key = x_api_key or bearer_token

    if configured_key:
        if supplied_key and hmac.compare_digest(supplied_key, configured_key):
            return {"authenticated": True, "method": "api_key"}

        if auth_mode == "firebase" and bearer_token:
            try:
                decoded = firebase_auth.verify_id_token(bearer_token)
                return {
                    "authenticated": True,
                    "method": "firebase_id_token",
                    "uid": decoded.get("uid")
                }
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired Firebase authentication token"
                ) from exc

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API credentials"
        )

    if auth_mode == "firebase" or require_auth:
        if not bearer_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required"
            )
        try:
            decoded = firebase_auth.verify_id_token(bearer_token)
            return {
                "authenticated": True,
                "method": "firebase_id_token",
                "uid": decoded.get("uid")
            }
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Firebase authentication token"
            ) from exc

    return {"authenticated": False, "method": "local_dev"}
