from trainpilot.api.security import mint_session_cookie, verify_password, verify_session_cookie


def test_password_verification_works() -> None:
    assert verify_password("trainpilot-local-password")
    assert not verify_password("wrong-password")


def test_session_cookie_roundtrip() -> None:
    cookie = mint_session_cookie(max_age_seconds=60)
    payload = verify_session_cookie(cookie)
    assert payload.exp > 0
