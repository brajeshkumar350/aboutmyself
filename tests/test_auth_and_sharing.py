from profile_ai.auth import hash_password, verify_password
from profile_ai.sharing import create_profile_token, verify_profile_token


def test_password_verification():
    password_hash = hash_password("candidate-password", iterations=10_000)

    assert verify_password("candidate-password", password_hash)
    assert not verify_password("wrong-password", password_hash)


def test_profile_token_verification():
    secret = "test-long-secret"
    token = create_profile_token(secret, "profile-123")

    assert verify_profile_token(secret, "profile-123", token)
    assert not verify_profile_token(secret, "profile-456", token)
