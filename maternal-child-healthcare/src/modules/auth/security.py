"""Cryptographic password hashing, OTP generation, and constant-time verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
_DUMMY_HASH = (
    "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA=="
    "$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
)


def hash_password(password: str) -> str:
    """Hash password using memory-hard scrypt KDF with a 128-bit random salt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(derived).decode("ascii")
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_b64}${hash_b64}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash in constant time."""
    try:
        scheme, n_str, r_str, p_str, salt_b64, hash_b64 = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(hash_b64.encode("ascii"))
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n_str),
            r=int(r_str),
            p=int(p_str),
            dklen=len(expected),
        )
        return hmac.compare_digest(derived, expected)
    except Exception:
        return False


def dummy_password_check(password: str) -> None:
    """Run constant-work scrypt check when a login identifier is not found."""
    verify_password(password, _DUMMY_HASH)


def generate_numeric_otp(digits: int = 6) -> str:
    """Generate a cryptographically random 6-digit numeric OTP."""
    upper = 10**digits
    return f"{secrets.randbelow(upper):0{digits}d}"


def hash_otp(otp: str) -> str:
    """Compute SHA-256 hex digest for single-use OTP storage."""
    return hashlib.sha256(otp.strip().encode("utf-8")).hexdigest()


def verify_otp_hash(otp: str, stored_hash: str | None) -> bool:
    """Verify OTP against stored SHA-256 hex digest in constant time."""
    if not stored_hash:
        return False
    candidate = hash_otp(otp)
    return hmac.compare_digest(candidate, stored_hash)
