from bdalpr.backend.auth import (
    MINIMUM_API_TOKEN_LENGTH,
    generate_api_token,
    verify_bearer_token,
)


def test_generated_api_token_has_sufficient_entropy_length() -> None:
    token = generate_api_token()
    assert len(token) >= MINIMUM_API_TOKEN_LENGTH
    assert verify_bearer_token(f"Bearer {token}", token)


def test_bearer_validation_rejects_missing_malformed_and_wrong_tokens() -> None:
    expected = "x" * MINIMUM_API_TOKEN_LENGTH
    assert not verify_bearer_token(None, expected)
    assert not verify_bearer_token("Basic " + expected, expected)
    assert not verify_bearer_token("Bearer " + "y" * MINIMUM_API_TOKEN_LENGTH, expected)
    assert not verify_bearer_token("Bearer " + expected, "short")
    assert not verify_bearer_token("Bearer " + expected, None)
