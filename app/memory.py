from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Memory


def normalize_text(value: str) -> str:
    return " ".join((value or "").strip().split())


def save_memory(
    user_id: str,
    content: str,
    bucket: str = "general",
    source: str = "manual",
) -> dict:
    cleaned_user_id = str(user_id).strip()
    cleaned_content = normalize_text(content)
    cleaned_bucket = normalize_text(bucket).lower() or "general"
    cleaned_source = normalize_text(source).lower() or "manual"

    if not cleaned_user_id:
        raise ValueError("user_id is required")

    if not cleaned_content:
        raise ValueError("content cannot be empty")

    db: Session = SessionLocal()
    try:
        memory = Memory(
            user_id=cleaned_user_id,
            content=cleaned_content,
            bucket=cleaned_bucket,
            source=cleaned_source,
        )
        db.add(memory)
        db.commit()
        db.refresh(memory)

        return {
            "id": memory.id,
            "user_id": memory.user_id,
            "content": memory.content,
            "bucket": memory.bucket,
            "source": memory.source,
            "created_at": memory.created_at.isoformat() if memory.created_at else None,
        }
    finally:
        db.close()


def get_memories(
    user_id: str,
    limit: int = 20,
    bucket: Optional[str] = None,
) -> list[dict]:
    cleaned_user_id = str(user_id).strip()
    if not cleaned_user_id:
        return []

    limit_value = max(1, int(limit))

    db: Session = SessionLocal()
    try:
        query = db.query(Memory).filter(Memory.user_id == cleaned_user_id)

        if bucket:
            query = query.filter(Memory.bucket == normalize_text(bucket).lower())

        rows = query.order_by(desc(Memory.id)).limit(limit_value).all()

        return [
            {
                "id": row.id,
                "user_id": row.user_id,
                "content": row.content,
                "bucket": row.bucket,
                "source": row.source,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    finally:
        db.close()


def search_memories(
    user_id: str,
    query: str,
    limit: int = 10,
    bucket: Optional[str] = None,
) -> list[dict]:
    cleaned_user_id = str(user_id).strip()
    cleaned_query = normalize_text(query)

    if not cleaned_user_id or not cleaned_query:
        return []

    limit_value = max(1, int(limit))

    db: Session = SessionLocal()
    try:
        q = db.query(Memory).filter(
            Memory.user_id == cleaned_user_id,
            Memory.content.ilike(f"%{cleaned_query}%"),
        )

        if bucket:
            q = q.filter(Memory.bucket == normalize_text(bucket).lower())

        rows = q.order_by(desc(Memory.id)).limit(limit_value).all()

        return [
            {
                "id": row.id,
                "user_id": row.user_id,
                "content": row.content,
                "bucket": row.bucket,
                "source": row.source,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    finally:
        db.close()


def delete_memory(memory_id: int, user_id: Optional[str] = None) -> bool:
    db: Session = SessionLocal()
    try:
        q = db.query(Memory).filter(Memory.id == memory_id)

        if user_id:
            q = q.filter(Memory.user_id == str(user_id).strip())

        row = q.first()
        if not row:
            return False

        db.delete(row)
        db.commit()
        return True
    finally:
        db.close()