
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from dotenv import load_dotenv
from pwdlib import PasswordHash


PROJECT_ROOT = Path(__file__).resolve().parents[4]
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(dotenv_path=ENV_FILE)

SECRET_KEY = os.getenv("RECOVERAI_SECRET_KEY")

if not SECRET_KEY or not SECRET_KEY.strip():
    raise RuntimeError(
        f"RECOVERAI_SECRET_KEY is missing. Expected it in: {ENV_FILE}"
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    if not isinstance(password, str) or not password:
        raise ValueError("Password must be a non-empty string.")

    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    if not isinstance(plain_password, str):
        return False

    if not isinstance(hashed_password, str) or not hashed_password:
        return False

    try:
        return password_hash.verify(
            plain_password,
            hashed_password,
        )
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str,
    tenant_id: str,
) -> str:
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Token subject is required.")

    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("Token tenant_id is required.")

    now = datetime.now(timezone.utc)

    payload = {
        "sub": subject,
        "tenant_id": tenant_id,
        "iat": now,
        "exp": now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        ),
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    if not isinstance(token, str) or not token.strip():
        raise jwt.InvalidTokenError("Missing token.")

    return jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        options={
            "require": [
                "sub",
                "tenant_id",
                "iat",
                "exp",
            ],
        },
    )
