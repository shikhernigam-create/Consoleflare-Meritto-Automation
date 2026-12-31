
import hashlib
import hmac
import secrets
import base64


ITERATIONS = 310_000


def hash_password(password: str) -> str:
    """Create a salted PBKDF2 password hash."""

    if not password:
        raise ValueError("Password cannot be empty.")

    salt = secrets.token_bytes(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )

    salt_encoded = base64.urlsafe_b64encode(salt).decode("utf-8")
    hash_encoded = base64.urlsafe_b64encode(
        password_hash
    ).decode("utf-8")

    return (
        f"pbkdf2_sha256${ITERATIONS}"
        f"${salt_encoded}${hash_encoded}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against its stored hash."""

    try:
        algorithm, iterations, salt_encoded, hash_encoded = (
            stored_hash.split("$")
        )

        if algorithm != "pbkdf2_sha256":
            return False

        salt = base64.urlsafe_b64decode(salt_encoded)
        expected_hash = base64.urlsafe_b64decode(hash_encoded)

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            int(iterations)
        )

        return hmac.compare_digest(
            actual_hash,
            expected_hash
        )

    except (ValueError, TypeError):
        return False
