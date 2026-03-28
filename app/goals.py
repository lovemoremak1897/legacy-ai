import sqlite3
from pathlib import Path

DB_PATH = Path("legacy.db")

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS savings_goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    account_type TEXT NOT NULL DEFAULT 'personal',
    name TEXT NOT NULL,
    goal_type TEXT NOT NULL,
    target_amount REAL NOT NULL,
    current_amount REAL NOT NULL DEFAULT 0,
    target_date TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")
conn.commit()

cursor.execute("PRAGMA table_info(savings_goals)")
columns = [row[1] for row in cursor.fetchall()]
if "account_type" not in columns:
    cursor.execute("ALTER TABLE savings_goals ADD COLUMN account_type TEXT NOT NULL DEFAULT 'personal'")
    conn.commit()


def create_goal(
    user_id: str,
    account_type: str,
    name: str,
    goal_type: str,
    target_amount: float,
    current_amount: float = 0,
    target_date: str | None = None
) -> None:
    cursor.execute(
        """
        INSERT INTO savings_goals
        (user_id, account_type, name, goal_type, target_amount, current_amount, target_date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, account_type, name, goal_type, target_amount, current_amount, target_date)
    )
    conn.commit()


def add_to_goal(user_id: str, goal_id: int, amount: float) -> None:
    cursor.execute(
        """
        UPDATE savings_goals
        SET current_amount = current_amount + ?
        WHERE id = ? AND user_id = ?
        """,
        (amount, goal_id, user_id)
    )
    conn.commit()


def get_goals(user_id: str, account_type: str | None = None) -> list[dict]:
    if account_type:
        cursor.execute(
            """
            SELECT id, account_type, name, goal_type, target_amount, current_amount, target_date, created_at
            FROM savings_goals
            WHERE user_id = ? AND account_type = ?
            ORDER BY id DESC
            """,
            (user_id, account_type)
        )
    else:
        cursor.execute(
            """
            SELECT id, account_type, name, goal_type, target_amount, current_amount, target_date, created_at
            FROM savings_goals
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,)
        )

    rows = cursor.fetchall()

    goals = []
    for row in rows:
        target_amount = float(row[4])
        current_amount = float(row[5])
        progress = 0 if target_amount == 0 else round((current_amount / target_amount) * 100, 2)

        goals.append({
            "id": row[0],
            "account_type": row[1],
            "name": row[2],
            "goal_type": row[3],
            "target_amount": target_amount,
            "current_amount": current_amount,
            "remaining_amount": round(target_amount - current_amount, 2),
            "progress_percent": progress,
            "target_date": row[6],
            "created_at": row[7]
        })

    return goals