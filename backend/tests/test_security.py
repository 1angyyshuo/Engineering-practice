"""Encryption + password hashing tests."""
from litequery.core import security


def test_encrypt_decrypt_roundtrip():
    enc = security.encrypt_value("s3cret-pw")
    assert enc != "s3cret-pw"
    assert security.decrypt_value(enc) == "s3cret-pw"


def test_encrypt_empty_stays_empty():
    assert security.encrypt_value("") == ""
    assert security.decrypt_value("") == ""


def test_decrypt_garbage_returns_empty():
    assert security.decrypt_value("not-a-real-token") == ""


def test_password_hash_and_verify():
    h = security.hash_password("admin123")
    assert h != "admin123"
    assert security.verify_password("admin123", h) is True
    assert security.verify_password("wrong", h) is False


def test_password_hash_is_salting():
    h1 = security.hash_password("same")
    h2 = security.hash_password("same")
    assert h1 != h2  # different salts
    assert security.verify_password("same", h1) and security.verify_password("same", h2)
