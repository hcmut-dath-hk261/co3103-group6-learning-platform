from app.security import hash_password, verify_password


def test_hash_is_not_the_password_and_verifies():
    hashed = hash_password("correct horse battery")
    assert "correct horse battery" not in hashed
    assert verify_password("correct horse battery", hashed)


def test_wrong_password_does_not_verify():
    assert not verify_password("wrong password", hash_password("correct horse battery"))


def test_same_password_hashes_differently_each_time():
    assert hash_password("correct horse battery") != hash_password("correct horse battery")


def test_malformed_hash_does_not_verify():
    # Seed và test cũ lưu password_hash="x"; đăng nhập vào tài khoản đó phải ra 401, không phải 500.
    assert not verify_password("x", "x")
