import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Only load .env locally, not on Render
if not os.getenv("RENDER"):
    load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgres://", "postgresql+psycopg://", 1
    )
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )

print("DATABASE_URL loaded:", bool(DATABASE_URL))
print(
    "DATABASE_URL looks local:",
    ("localhost" in DATABASE_URL or "127.0.0.1" in DATABASE_URL) if DATABASE_URL else None,
)
print(
    "DATABASE_URL starts with:",
    DATABASE_URL[:80] if DATABASE_URL else "MISSING",
)

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is not set")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    future=True,
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from app.models import Memory, Transaction, Task
    from app.nexus import models as nexus_models

    Base.metadata.create_all(bind=engine)
