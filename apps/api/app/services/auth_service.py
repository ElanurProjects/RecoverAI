
import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    hash_password,
    verify_password,
)
from app.domain.models import User


# Random dummy hash used to reduce account-enumeration timing differences.
# It is generated independently for each application process.
DUMMY_PASSWORD_HASH = hash_password(
    secrets.token_urlsafe(32)
)


def normalize_email(email: str) -> str:
    if not isinstance(email, str):
        raise ValueError("A valid email address is required.")

    normalized = email.strip().lower()

    if not normalized:
        raise ValueError("A valid email address is required.")

    return normalized


def get_user_by_email(
    db: Session,
    email: str,
) -> User | None:
    normalized_email = normalize_email(email)

    statement = select(User).where(
        User.email == normalized_email
    )

    return db.execute(statement).scalar_one_or_none()


def register_user(
    db: Session,
    email: str,
    password: str,
    tenant_id: str,
) -> User:
    normalized_email = normalize_email(email)

    if not isinstance(password, str) or not (
        12 <= len(password) <= 128
    ):
        raise ValueError(
            "Password must contain between 12 and 128 characters."
        )

    if not isinstance(tenant_id, str):
        raise ValueError("A valid tenant identifier is required.")

    normalized_tenant_id = tenant_id.strip()

    if not 3 <= len(normalized_tenant_id) <= 100:
        raise ValueError("A valid tenant identifier is required.")

    existing_user = get_user_by_email(
        db,
        normalized_email,
    )

    if existing_user is not None:
        raise ValueError(
            "An account with this email already exists."
        )

    user = User(
        email=normalized_email,
        hashed_password=hash_password(password),
        tenant_id=normalized_tenant_id,
        is_active=True,
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)

    except IntegrityError as exc:
        db.rollback()

        raise ValueError(
            "The account could not be created. "
            "The email may already be registered."
        ) from exc

    except Exception:
        db.rollback()
        raise

    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> User | None:
    if not isinstance(password, str):
        return None

    try:
        normalized_email = normalize_email(email)
    except ValueError:
        verify_password(
            password,
            DUMMY_PASSWORD_HASH,
        )
        return None

    user = get_user_by_email(
        db,
        normalized_email,
    )

    if user is None:
        verify_password(
            password,
            DUMMY_PASSWORD_HASH,
        )
        return None

    password_valid = verify_password(
        password,
        user.hashed_password,
    )

    if not password_valid or not user.is_active:
        return None

    return user
