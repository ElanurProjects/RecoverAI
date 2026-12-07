
import hmac
import os
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.auth_protection import (
    auth_rate_limiter,
    get_client_identifier,
)
from app.core.database import get_db
from app.core.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    decode_access_token,
)
from app.domain.models import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    register_user,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized_exception():
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _get_allowed_tenant_ids() -> set[str]:
    configured_ids = os.getenv(
        "RECOVERAI_ALLOWED_TENANT_IDS",
        "",
    )

    return {
        tenant_id.strip()
        for tenant_id in configured_ids.split(",")
        if tenant_id.strip()
    }


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise _unauthorized_exception()

    try:
        payload = decode_access_token(
            credentials.credentials
        )

        subject = payload.get("sub")
        token_tenant_id = payload.get("tenant_id")

        if not isinstance(subject, str):
            raise ValueError("Invalid token subject.")

        if not isinstance(token_tenant_id, str):
            raise ValueError("Invalid tenant claim.")

        if not token_tenant_id.strip():
            raise ValueError("Empty tenant claim.")

        user_id = UUID(subject)

    except (
        InvalidTokenError,
        ValueError,
        KeyError,
        TypeError,
    ):
        raise _unauthorized_exception()

    user = db.get(User, user_id)

    if (
        user is None
        or not user.is_active
        or user.tenant_id != token_tenant_id
    ):
        raise _unauthorized_exception()

    return user


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: Request,
    registration: RegisterRequest,
    db: Session = Depends(get_db),
):
    client_ip = get_client_identifier(
        request.client.host if request.client else None
    )

    auth_rate_limiter.enforce(
        key=f"register:{client_ip}",
        limit=5,
        window_seconds=3600,
    )

    expected_key = os.getenv(
        "RECOVERAI_REGISTRATION_KEY"
    )

    supplied_key = registration.registration_key

    if (
        not expected_key
        or not hmac.compare_digest(
            supplied_key,
            expected_key,
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is not authorized.",
        )

    allowed_tenant_ids = _get_allowed_tenant_ids()

    if not allowed_tenant_ids:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Registration is not configured.",
        )

    if registration.tenant_id not in allowed_tenant_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is not authorized for this tenant.",
        )

    try:
        user = register_user(
            db=db,
            email=registration.email,
            password=registration.password,
            tenant_id=registration.tenant_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return UserResponse(
        id=str(user.id),
        email=user.email,
        tenant_id=user.tenant_id,
        is_active=user.is_active,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    request: Request,
    credentials: LoginRequest,
    db: Session = Depends(get_db),
):
    client_ip = get_client_identifier(
        request.client.host if request.client else None
    )

    auth_rate_limiter.enforce(
        key=(
            f"login:{client_ip}:"
            f"{credentials.email.lower()}"
        ),
        limit=10,
        window_seconds=900,
    )

    user = authenticate_user(
        db=db,
        email=credentials.email,
        password=credentials.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        subject=str(user.id),
        tenant_id=user.tenant_id,
    )

    return TokenResponse(
        access_token=token,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return UserResponse(
        id=str(current_user.id),
        email=current_user.email,
        tenant_id=current_user.tenant_id,
        is_active=current_user.is_active,
    )
