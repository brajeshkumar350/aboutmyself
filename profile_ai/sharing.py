from __future__ import annotations

import hashlib
import hmac


def create_profile_token(secret: str, profile_id: str) -> str:
    if not secret:
        raise ValueError("PROFILE_LINK_SECRET is required.")
    return hmac.new(
        secret.encode("utf-8"),
        profile_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_profile_token(secret: str, profile_id: str, token: str) -> bool:
    if not secret or not profile_id or not token:
        return False
    expected = create_profile_token(secret, profile_id)
    return hmac.compare_digest(expected, token)
