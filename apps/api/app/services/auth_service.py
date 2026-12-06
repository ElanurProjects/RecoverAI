
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.models import User
from app.core.security import hash_password, verify_password


def get_user_by_email(db: Session, email: str):
    normalized_email = email.strip().lower()

    statement = select(User).where(
        User.email == normalized_email
    )

    return db.execute(statement).scalar_one_or_none()


def register_user(
    db: Session,
    email: str,
    password: str,
    tenant_id: str,
):
    normalized_email = email.strip().lower()

    if get_user_by_email(db, normalized_email):
        raise ValueError("An account with this email already exists.")

    user = User(
        email=normalized_email,
        hashed_password=hash_password(password),
        tenant_id=tenant_id.strip(),
        is_active=True,
    )

    db.add(user)

    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise ValueError("The account could not be created.")

    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str,
):
    user = get_user_by_email(db, email)

    if user is None or not user.is_active:
        return None

    if not verify_password(password, user.hashed_password):
        return None

    return user
