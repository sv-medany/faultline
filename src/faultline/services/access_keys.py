import hashlib
import secrets


def new_access_key() -> str:
    """256 random bits from the operating system. The prefix helps secret scanners find leaks."""
    return f"flt_{secrets.token_urlsafe(32)}"


def hash_access_key(key: str) -> str:
    # Slow hashes protect passwords, which people can guess. Nobody can guess 256 random bits.
    return hashlib.sha256(key.encode()).hexdigest()
