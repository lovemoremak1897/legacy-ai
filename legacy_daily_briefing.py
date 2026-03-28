from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter


# ============================================================
# LEGACY Daily Executive Briefing
# ------------------------------------------------------------
# Adds:
# - daily briefing endpoint
# - top priorities
# - overdue/open tasks
# - people to move on
# - active goals
# - recommended next move
# ============================================================


@dataclass
class BriefingSettings:
    db_path: str = str(Path(__file__).with_name("legacy.db"))
    max_tasks: int = 5
    max_people: int = 5
    max_goals: int = 5
    max_conversation_items: int = 5


settings = BriefingSettings()
router = APIRouter(prefix="/briefing", tags=["daily-briefing"])


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def safe_json_loads(value: str) -> Any:
    try:
        return json.loads(value)
    except Exception:
        return value


class Database:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn


class DailyBriefingEngine:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_open_tasks(self) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, status, created_at
                FROM tasks
                WHERE status = 'open'
                ORDER BY id DESC
                LIMIT ?
                """,
                (settings.max_tasks,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_top_people(self) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, name, company, role, importance_score, updated_at
                FROM people
                ORDER BY importance_score DESC, updated_at DESC
                LIMIT ?
                """,
                (settings.max_people,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_goals(self) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT bucket, key, value, updated_at
                FROM memories
                WHERE bucket = 'goals'
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (settings.max_goals,),
            ).fetchall()
        items: List[Dict[str, Any]] = []
        for row in rows:
            items.append(
                {
                    "bucket": row["bucket"],
                    "key": row["key"],
                    "value": safe_json_loads(row["value"]),
                    "updated_at": row["updated_at"],
                }
            )
        return items

    def get_recent_conversation(self, session_id: str) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT user_message, legacy_response, provider, created_at
                FROM conversations
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, settings.max_conversation_items),
            ).fetchall()
        return [dict(row) for row in rows]

    def build_priorities(
        self,
        tasks: List[Dict[str, Any]],
        people: List[Dict[str, Any]],
        goals: List[Dict[str, Any]],
    ) -> List[str]:
        priorities: List[str] = []

        for task in tasks[:2]:
            priorities.append(f"Close task: {task['title']}")

        for person in people[:2]:
            label = person["name"]
            if person.get("company"):
                label += f" ({person['company']})"
            priorities.append(f"Move on relationship: {label}")

        for goal in goals[:1]:
            goal_text = goal.get("value", {})
            if isinstance(goal_text, dict):
                goal_text = goal_text.get("text", goal.get("key", "goal"))
            priorities.append(f"Stay aligned to goal: {goal_text}")

        deduped: List[str] = []
        seen = set()
        for item in priorities:
            low = item.lower()
            if low not in seen:
                seen.add(low)
                deduped.append(item)
        return deduped[:5]

    def build_people_to_move(self, people: List[Dict[str, Any]]) -> List[str]:
        items: List[str] = []
        for person in people:
            text = person["name"]
            if person.get("role"):
                text += f" — {person['role']}"
            if person.get("company"):
                text += f" at {person['company']}"
            text += f" (importance {person['importance_score']}/10)"
            items.append(text)
        return items[:5]

    def build_opportunities_and_risks(
        self,
        tasks: List[Dict[str, Any]],
        people: List[Dict[str, Any]],
        recent_conversation: List[Dict[str, Any]],
    ) -> List[str]:
        items: List[str] = []
        if people:
            top = people[0]
            items.append(f"Top relationship leverage sits with {top['name']}.")
        if tasks:
            items.append(f"Execution risk: {len(tasks)} open task(s) still pending.")
        if recent_conversation:
            latest = recent_conversation[0]
            items.append(f"Latest conversation focus: {latest['user_message'][:100]}")
        return items[:4]

    def recommend_next_move(
        self,
        tasks: List[Dict[str, Any]],
        people: List[Dict[str, Any]],
        goals: List[Dict[str, Any]],
    ) -> str:
        if tasks:
            return f"Complete the highest-friction open task first: {tasks[0]['title']}"
        if people:
            person = people[0]
            return f"Advance your highest-value relationship next: {person['name']}"
        if goals:
            goal_text = goals[0].get("value", {})
            if isinstance(goal_text, dict):
                goal_text = goal_text.get("text", goals[0].get("key", "goal"))
            return f"Take one concrete action today that moves this goal: {goal_text}"
        return "Capture one meaningful goal or task so Legacy can guide your next move with precision."

    def build_briefing(self, session_id: str) -> Dict[str, Any]:
        tasks = self.get_open_tasks()
        people = self.get_top_people()
        goals = self.get_goals()
        recent_conversation = self.get_recent_conversation(session_id)

        briefing = {
            "generated_at": now_iso(),
            "session_id": session_id,
            "top_priorities": self.build_priorities(tasks, people, goals),
            "open_tasks": [task["title"] for task in tasks],
            "people_to_move_on": self.build_people_to_move(people),
            "active_goals": [
                goal.get("value", {}).get("text", goal.get("key")) if isinstance(goal.get("value"), dict)
                else goal.get("key")
                for goal in goals
            ],
            "opportunities_and_risks": self.build_opportunities_and_risks(tasks, people, recent_conversation),
            "recommended_next_move": self.recommend_next_move(tasks, people, goals),
        }
        return briefing

    def build_briefing_text(self, session_id: str) -> str:
        briefing = self.build_briefing(session_id)
        lines: List[str] = []
        lines.append("DAILY EXECUTIVE BRIEFING")
        lines.append("")

        lines.append("Top priorities")
        for idx, item in enumerate(briefing["top_priorities"], start=1):
            lines.append(f"{idx}. {item}")
        if not briefing["top_priorities"]:
            lines.append("1. No priorities captured yet.")

        lines.append("")
        lines.append("People to move on")
        for idx, item in enumerate(briefing["people_to_move_on"], start=1):
            lines.append(f"{idx}. {item}")
        if not briefing["people_to_move_on"]:
            lines.append("1. No important people captured yet.")

        lines.append("")
        lines.append("Active goals")
        for idx, item in enumerate(briefing["active_goals"], start=1):
            lines.append(f"{idx}. {item}")
        if not briefing["active_goals"]:
            lines.append("1. No goals saved yet.")

        lines.append("")
        lines.append("Opportunities and risks")
        for idx, item in enumerate(briefing["opportunities_and_risks"], start=1):
            lines.append(f"{idx}. {item}")
        if not briefing["opportunities_and_risks"]:
            lines.append("1. No signal yet.")

        lines.append("")
        lines.append(f"Recommended next move: {briefing['recommended_next_move']}")
        return "\n".join(lines)


# Wiring

db = Database(settings.db_path)
engine = DailyBriefingEngine(db)


@router.get("/daily/{session_id}")
def get_daily_briefing(session_id: str) -> Dict[str, Any]:
    return {"ok": True, "briefing": engine.build_briefing(session_id)}


@router.get("/daily/{session_id}/text")
def get_daily_briefing_text(session_id: str) -> Dict[str, Any]:
    return {"ok": True, "text": engine.build_briefing_text(session_id)}
