"""Database configuration, session management, and initialization using SQLAlchemy."""
import os
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from config import settings
from observability.logger import get_logger

logger = get_logger("database")

database_url = settings.database_url or os.getenv("DATABASE_URL", "sqlite:///./retail_recommendations.db")

# For SQLite, check_same_thread=False is required for multi-threaded FastAPI handlers
connect_args = {}
if database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency for yielding database session with automatic cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Creates all database tables defined in models if they do not exist, and seeds default demo user."""
    import db.models  # Ensure models are imported
    from db.models import User
    from db.auth import hash_password
    import datetime

    Base.metadata.create_all(bind=engine)
    logger.info("Database schema initialized successfully.")

    # Seed default demo account if not exists
    db = SessionLocal()
    try:
        demo_email = "shopper@amazonfashion.ai"
        existing = db.query(User).filter(User.email == demo_email).first()
        if not existing:
            demo_user = User(
                full_name="Fashion Connoisseur",
                email=demo_email,
                hashed_password=hash_password("AmazonStylist2026!"),
                last_login_at=datetime.datetime.now(datetime.timezone.utc),
            )
            db.add(demo_user)
            db.commit()
            logger.info("Default demo account seeded: shopper@amazonfashion.ai")
    except Exception as se:
        db.rollback()
        logger.warning(f"Demo user seeding skipped: {se}")
    finally:
        db.close()

