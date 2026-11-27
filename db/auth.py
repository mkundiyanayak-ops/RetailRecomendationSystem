"""Authentication utilities: secure password hashing, JWT token handling, and FastAPI route guards."""
import datetime
from typing import Any, Optional
import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from config import settings
from db.database import get_db
from db.models import User
from observability.logger import get_logger

logger = get_logger("auth")

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hashes plain text password securely using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies plain password against hashed password."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception as e:
        logger.warning(f"Password verification failure: {e}")
        return False


def create_access_token(user_id: str, email: str, expires_delta: Optional[datetime.timedelta] = None) -> str:
    """Creates signed JWT token with user ID and expiration."""
    if expires_delta:
        expire = datetime.datetime.now(datetime.timezone.utc) + expires_delta
    else:
        expire = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
            minutes=settings.jwt_access_token_expire_minutes
        )

    payload = {
        "sub": user_id,
        "email": email,
        "exp": expire,
        "iat": datetime.datetime.now(datetime.timezone.utc),
    }

    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Optional[dict]:
    """Decodes and validates JWT token."""
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        return payload
    except jwt.ExpiredSignatureError:
        logger.info("JWT token has expired.")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid JWT token: {e}")
        return None


def get_token_from_request(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[str]:
    """Extracts token from Authorization: Bearer header, URL query param, or Cookie."""
    if credentials and credentials.credentials:
        return credentials.credentials
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1].strip()
    token_param = request.query_params.get("token")
    if token_param:
        return token_param
    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        return cookie_token
    return None


def extract_token_str(request: Request, token: Any = None) -> Optional[str]:
    """Helper to extract token from arguments, Authorization header, query, or cookies."""
    if isinstance(token, str) and token.strip():
        return token.strip()
    auth_header = request.headers.get("Authorization") or request.headers.get("authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1].strip()
    token_param = request.query_params.get("token") or request.query_params.get("access_token")
    if token_param:
        return token_param
    cookie_token = request.cookies.get("access_token") or request.cookies.get("token")
    if cookie_token:
        return cookie_token
    return None


async def get_current_user(
    request: Request,
    token: Optional[str] = Depends(get_token_from_request),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency: protects routes and resolves authenticated User."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate authentication credentials. Please log in.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    actual_token = extract_token_str(request, token)
    if not actual_token:
        raise credentials_exception

    payload = decode_access_token(actual_token)
    if not payload or not payload.get("sub"):
        raise credentials_exception

    user_id = payload["sub"]
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account no longer exists.",
        )

    return user


async def get_optional_current_user(
    request: Request,
    token: Optional[str] = Depends(get_token_from_request),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """FastAPI dependency: resolves current user if authenticated, else returns None."""
    actual_token = extract_token_str(request, token)
    if not actual_token:
        return None
    payload = decode_access_token(actual_token)
    if not payload or not payload.get("sub"):
        return None
    user_id = payload["sub"]
    return db.query(User).filter(User.id == user_id).first()

