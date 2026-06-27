"""Credential encryption (Fernet) + password hashing (bcrypt)."""
from __future__ import annotations

from functools import lru_cache

import bcrypt
from cryptography.fernet import Fernet

from litequery.config import get_or_create_encryption_key


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    return Fernet(get_or_create_encryption_key())


def encrypt_value(plaintext: str) -> str:
    """Encrypt a string credential. Empty input → empty output."""
    if plaintext == "":
        return ""
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_value(token: str) -> str:
    """Decrypt a credential. Empty/blank input → empty string."""
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


# bcrypt truncates input at 72 bytes; we hash the sha256 of the password to
# support arbitrary-length passwords without surprising truncation.
import hashlib as _hashlib


def _bcrypt_digest(password: str) -> bytes:
    digest = _hashlib.sha256(password.encode("utf-8")).hexdigest().encode("utf-8")
    return bcrypt.hashpw(digest, bcrypt.gensalt(rounds=12))


def _bcrypt_verify(password: str, stored: str) -> bool:
    try:
        digest = _hashlib.sha256(password.encode("utf-8")).hexdigest().encode("utf-8")
        return bcrypt.checkpw(digest, stored.encode("utf-8"))
    except Exception:
        return False


def hash_password(password: str) -> str:
    return _bcrypt_digest(password).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    return _bcrypt_verify(password, password_hash)

