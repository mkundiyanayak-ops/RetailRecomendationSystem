"""Authentication router: User registration, login, logout, and profile."""
import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from db.database import get_db
from db.models import User, UserQuery, RecommendationHistory
from db.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)
from schemas.auth import (
    UserRegisterRequest,
    UserLoginRequest,
    UserProfileResponse,
    AuthTokenResponse,
)
from observability.logger import get_logger

logger = get_logger("auth_router")
router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(req: UserRegisterRequest, db: Session = Depends(get_db)):
    """Registers a new user account with hashed password and returns an auth token."""
    email_clean = req.email.strip().lower()
    existing_user = db.query(User).filter(User.email == email_clean).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists.",
        )

    hashed_pw = hash_password(req.password)
    new_user = User(
        full_name=req.full_name.strip(),
        email=email_clean,
        hashed_password=hashed_pw,
        last_login_at=datetime.datetime.now(datetime.timezone.utc),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(user_id=new_user.id, email=new_user.email)
    user_profile = UserProfileResponse(
        id=new_user.id,
        full_name=new_user.full_name,
        email=new_user.email,
        created_at=new_user.created_at.isoformat() if new_user.created_at else None,
        last_login_at=new_user.last_login_at.isoformat() if new_user.last_login_at else None,
        total_queries=0,
        total_recommendations=0,
    )
    logger.info(f"Registered new user account: {new_user.email}")
    return AuthTokenResponse(access_token=token, user=user_profile)


@router.post("/demo", response_model=AuthTokenResponse)
def demo_login(db: Session = Depends(get_db)):
    """Provides instant guest demo access with a pre-configured or auto-provisioned demo user."""
    demo_email = "shopper@amazonfashion.ai"
    user = db.query(User).filter(User.email == demo_email).first()
    if not user:
        user = User(
            full_name="Fashion Connoisseur",
            email=demo_email,
            hashed_password=hash_password("AmazonStylist2026!"),
            last_login_at=datetime.datetime.now(datetime.timezone.utc),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.last_login_at = datetime.datetime.now(datetime.timezone.utc)
        db.commit()

    token = create_access_token(user_id=user.id, email=user.email)
    q_count = db.query(UserQuery).filter(UserQuery.user_id == user.id).count()
    r_count = db.query(RecommendationHistory).filter(RecommendationHistory.user_id == user.id).count()

    user_profile = UserProfileResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        created_at=user.created_at.isoformat() if user.created_at else None,
        last_login_at=user.last_login_at.isoformat() if user.last_login_at else None,
        total_queries=q_count,
        total_recommendations=r_count,
    )
    logger.info("Demo guest login token issued.")
    return AuthTokenResponse(access_token=token, user=user_profile)


@router.post("/login", response_model=AuthTokenResponse)

def login_user(req: UserLoginRequest, db: Session = Depends(get_db)):
    """Authenticates user credentials and issues an access token."""
    from sqlalchemy import func
    email_clean = req.email.strip().lower()
    user = db.query(User).filter(
        (func.lower(User.email) == email_clean) | (func.lower(User.full_name) == email_clean)
    ).first()

    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password. Please check your credentials.",
        )

    user.last_login_at = datetime.datetime.now(datetime.timezone.utc)
    db.commit()

    token = create_access_token(user_id=user.id, email=user.email)
    q_count = db.query(UserQuery).filter(UserQuery.user_id == user.id).count()
    r_count = db.query(RecommendationHistory).filter(RecommendationHistory.user_id == user.id).count()

    user_profile = UserProfileResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        created_at=user.created_at.isoformat() if user.created_at else None,
        last_login_at=user.last_login_at.isoformat() if user.last_login_at else None,
        total_queries=q_count,
        total_recommendations=r_count,
    )
    logger.info(f"User logged in successfully: {user.email}")
    return AuthTokenResponse(access_token=token, user=user_profile)


@router.post("/logout")
def logout_user():
    """Logs out the active session."""
    return {"status": "success", "message": "Logged out successfully."}


@router.get("/me", response_model=UserProfileResponse)
def get_current_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns profile information for the authenticated user."""
    q_count = db.query(UserQuery).filter(UserQuery.user_id == current_user.id).count()
    r_count = db.query(RecommendationHistory).filter(RecommendationHistory.user_id == current_user.id).count()

    return UserProfileResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        created_at=current_user.created_at.isoformat() if current_user.created_at else None,
        last_login_at=current_user.last_login_at.isoformat() if current_user.last_login_at else None,
        total_queries=q_count,
        total_recommendations=r_count,
    )
