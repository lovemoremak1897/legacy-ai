from typing import Optional

from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Transaction


def normalize_tx_type(tx_type: str) -> str:
    value = (tx_type or "").strip().lower()

    if value in {"income", "expense", "saving", "savings"}:
        return "saving" if value == "savings" else value

    raise ValueError("tx_type must be one of: income, expense, saving")


def add_transaction(
    user_id: str,
    account_type: str,
    tx_type: str,
    category: str,
    amount: float,
    note: str = "",
) -> dict:
    normalized_type = normalize_tx_type(tx_type)
    normalized_account = (account_type or "personal").strip().lower()
    normalized_category = (category or "general").strip().lower()
    normalized_user_id = str(user_id).strip()

    try:
        amount_value = float(amount)
    except (TypeError, ValueError):
        raise ValueError("amount must be numeric")

    db: Session = SessionLocal()
    try:
        tx = Transaction(
            user_id=normalized_user_id,
            account_type=normalized_account,
            type=normalized_type,
            category=normalized_category,
            amount=amount_value,
            note=note or "",
        )
        db.add(tx)
        db.commit()
        db.refresh(tx)

        return {
            "id": tx.id,
            "user_id": tx.user_id,
            "account_type": tx.account_type,
            "type": tx.type,
            "tx_type": tx.type,
            "category": tx.category,
            "amount": float(tx.amount),
            "note": tx.note,
            "created_at": tx.created_at.isoformat() if tx.created_at else None,
        }
    finally:
        db.close()


def get_transactions(
    user_id: str,
    account_type: Optional[str] = None,
    limit: int = 20,
) -> list[dict]:
    normalized_user_id = str(user_id).strip()
    limit_value = max(1, int(limit))

    db: Session = SessionLocal()
    try:
        query = db.query(Transaction).filter(Transaction.user_id == normalized_user_id)

        if account_type:
            query = query.filter(Transaction.account_type == account_type.strip().lower())

        rows = query.order_by(desc(Transaction.id)).limit(limit_value).all()

        return [
            {
                "id": row.id,
                "user_id": row.user_id,
                "account_type": row.account_type,
                "type": row.type,
                "tx_type": row.type,
                "category": row.category,
                "amount": float(row.amount),
                "note": row.note,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    finally:
        db.close()


def get_budget_summary(user_id: str, account_type: Optional[str] = None) -> dict:
    normalized_user_id = str(user_id).strip()

    db: Session = SessionLocal()
    try:
        base_query = db.query(Transaction).filter(Transaction.user_id == normalized_user_id)

        if account_type:
            base_query = base_query.filter(Transaction.account_type == account_type.strip().lower())

        income = (
            base_query.filter(Transaction.type == "income")
            .with_entities(func.coalesce(func.sum(Transaction.amount), 0.0))
            .scalar()
        ) or 0.0

        expenses = (
            base_query.filter(Transaction.type == "expense")
            .with_entities(func.coalesce(func.sum(Transaction.amount), 0.0))
            .scalar()
        ) or 0.0

        savings = (
            base_query.filter(Transaction.type == "saving")
            .with_entities(func.coalesce(func.sum(Transaction.amount), 0.0))
            .scalar()
        ) or 0.0

        available_balance = float(income) - float(expenses) - float(savings)
        net_cashflow = float(income) - float(expenses)

        category_rows = (
            base_query.filter(Transaction.type == "expense")
            .with_entities(
                Transaction.category,
                func.coalesce(func.sum(Transaction.amount), 0.0).label("total"),
            )
            .group_by(Transaction.category)
            .order_by(func.sum(Transaction.amount).desc())
            .all()
        )

        transaction_count = base_query.count()

        return {
            "account_type": account_type or "all",
            "transaction_count": transaction_count,
            "income": round(float(income), 2),
            "expenses": round(float(expenses), 2),
            "savings": round(float(savings), 2),
            "net_cashflow": round(float(net_cashflow), 2),
            "available_balance": round(float(available_balance), 2),
            "expense_categories": [
                {"category": row[0], "total": float(row[1])}
                for row in category_rows
            ],
        }
    finally:
        db.close()


def get_full_financial_overview(user_id: str) -> dict:
    return {
        "business": get_budget_summary(user_id, "business"),
        "personal": get_budget_summary(user_id, "personal"),
        "combined": get_budget_summary(user_id, None),
    }