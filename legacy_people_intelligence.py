from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


# ============================================================
# LEGACY People Intelligence Module
# ------------------------------------------------------------
# Purpose:
# - store people/contact intelligence
# - generate compact strategic briefs
# - keep signal high and junk low
#
# Add this module to your project, then wire its router into
# your main FastAPI app.
# ============================================================


@dataclass
class PeopleSettings:
    db_path: str = str(Path(__file__).with_name("legacy.db"))


settings = PeopleSettings()
router = APIRouter(prefix="/people", tags=["people-intelligence"])


# =========================
# Database helpers
# =========================
class Database:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS people (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    company TEXT,
                    role TEXT,
                    location TEXT,
                    relationship_type TEXT,
                    importance_score INTEGER NOT NULL DEFAULT 5,
                    status TEXT NOT NULL DEFAULT 'active',
                    source TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS people_insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    person_id INTEGER NOT NULL,
                    insight_type TEXT NOT NULL,
                    insight_text TEXT NOT NULL,
                    priority_score INTEGER NOT NULL DEFAULT 5,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(person_id) REFERENCES people(id)
                );

                CREATE TABLE IF NOT EXISTS people_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    person_id INTEGER NOT NULL,
                    action_text TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    due_date TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(person_id) REFERENCES people(id)
                );
                """
            )


# =========================
# Utilities
# =========================
def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def json_or_none(value: Optional[str]) -> Optional[Any]:
    if not value:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


# =========================
# Models
# =========================
class PersonCreate(BaseModel):
    name: str = Field(..., min_length=1)
    company: Optional[str] = None
    role: Optional[str] = None
    location: Optional[str] = None
    relationship_type: Optional[str] = None
    importance_score: int = Field(5, ge=1, le=10)
    status: str = "active"
    source: Optional[str] = None
    notes: Optional[str] = None


class PersonInsightCreate(BaseModel):
    insight_type: str = Field(..., min_length=1, description="e.g. opportunity, risk, personality, business, context")
    insight_text: str = Field(..., min_length=1)
    priority_score: int = Field(5, ge=1, le=10)


class PersonActionCreate(BaseModel):
    action_text: str = Field(..., min_length=1)
    due_date: Optional[str] = None


# =========================
# Engine
# =========================
class PeopleIntelligenceEngine:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_person(self, payload: PersonCreate) -> Dict[str, Any]:
        ts = now_iso()
        with self.db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO people (
                    name, company, role, location, relationship_type,
                    importance_score, status, source, notes, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.name.strip(),
                    payload.company,
                    payload.role,
                    payload.location,
                    payload.relationship_type,
                    payload.importance_score,
                    payload.status,
                    payload.source,
                    payload.notes,
                    ts,
                    ts,
                ),
            )
            person_id = cursor.lastrowid
        return self.get_person(person_id)

    def find_person_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM people WHERE lower(name) = lower(?)",
                (name.strip(),),
            ).fetchone()
        if not row:
            return None
        return dict(row)

    def get_person(self, person_id: int) -> Dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM people WHERE id = ?", (person_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Person not found")
        person = dict(row)
        person["insights"] = self.list_insights(person_id)
        person["actions"] = self.list_actions(person_id)
        person["brief"] = self.build_brief(person_id)
        return person

    def list_people(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM people ORDER BY importance_score DESC, updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def add_insight(self, person_id: int, payload: PersonInsightCreate) -> Dict[str, Any]:
        ts = now_iso()
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO people_insights (person_id, insight_type, insight_text, priority_score, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (person_id, payload.insight_type, payload.insight_text, payload.priority_score, ts),
            )
            conn.execute(
                "UPDATE people SET updated_at = ? WHERE id = ?",
                (ts, person_id),
            )
        return {"ok": True, "person_id": person_id, "response": "Insight added."}

    def add_action(self, person_id: int, payload: PersonActionCreate) -> Dict[str, Any]:
        ts = now_iso()
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO people_actions (person_id, action_text, due_date, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (person_id, payload.action_text, payload.due_date, ts),
            )
            conn.execute(
                "UPDATE people SET updated_at = ? WHERE id = ?",
                (ts, person_id),
            )
        return {"ok": True, "person_id": person_id, "response": "Action added."}

    def list_insights(self, person_id: int) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, insight_type, insight_text, priority_score, created_at
                FROM people_insights
                WHERE person_id = ?
                ORDER BY priority_score DESC, id DESC
                """,
                (person_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_actions(self, person_id: int) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, action_text, status, due_date, created_at
                FROM people_actions
                WHERE person_id = ?
                ORDER BY id DESC
                """,
                (person_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def build_brief(self, person_id: int) -> Dict[str, Any]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM people WHERE id = ?", (person_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Person not found")

        person = dict(row)
        insights = self.list_insights(person_id)
        actions = self.list_actions(person_id)

        top_insights = insights[:5]
        open_actions = [a for a in actions if a["status"] == "open"][:3]

        why_it_matters_parts = []
        if person.get("company"):
            why_it_matters_parts.append(f"connected to {person['company']}")
        if person.get("role"):
            why_it_matters_parts.append(f"role: {person['role']}")
        if person.get("relationship_type"):
            why_it_matters_parts.append(f"relationship: {person['relationship_type']}")

        return {
            "name": person["name"],
            "headline": self._headline(person),
            "why_it_matters": ", ".join(why_it_matters_parts) if why_it_matters_parts else "Strategic context not fully defined yet.",
            "top_insights": top_insights,
            "open_actions": open_actions,
            "next_move": self._next_move(top_insights, open_actions),
        }

    def _headline(self, person: Dict[str, Any]) -> str:
        chunks = [person["name"]]
        if person.get("role"):
            chunks.append(person["role"])
        if person.get("company"):
            chunks.append(person["company"])
        return " | ".join(chunks)

    def _next_move(self, insights: List[Dict[str, Any]], actions: List[Dict[str, Any]]) -> str:
        if actions:
            return actions[0]["action_text"]
        if insights:
            top = insights[0]
            if top["insight_type"].lower() == "opportunity":
                return "Follow up while the opportunity is still warm."
            if top["insight_type"].lower() == "risk":
                return "Approach carefully and verify the weak points before advancing."
        return "Capture one useful next action so this profile becomes operational, not just informational."


# =========================
# Wiring
# =========================
db = Database(settings.db_path)
engine = PeopleIntelligenceEngine(db)


# =========================
# Routes
# =========================
@router.post("")
def create_person(payload: PersonCreate) -> Dict[str, Any]:
    existing = engine.find_person_by_name(payload.name)
    if existing:
        raise HTTPException(status_code=409, detail="A person with that name already exists")
    return {"ok": True, "person": engine.create_person(payload)}


@router.get("")
def list_people(limit: int = 50) -> Dict[str, Any]:
    return {"ok": True, "items": engine.list_people(limit=limit)}


@router.get("/{person_id}")
def get_person(person_id: int) -> Dict[str, Any]:
    return {"ok": True, "person": engine.get_person(person_id)}


@router.post("/{person_id}/insights")
def add_insight(person_id: int, payload: PersonInsightCreate) -> Dict[str, Any]:
    engine.get_person(person_id)
    return engine.add_insight(person_id, payload)


@router.post("/{person_id}/actions")
def add_action(person_id: int, payload: PersonActionCreate) -> Dict[str, Any]:
    engine.get_person(person_id)
    return engine.add_action(person_id, payload)


@router.get("/{person_id}/brief")
def get_brief(person_id: int) -> Dict[str, Any]:
    return {"ok": True, "brief": engine.build_brief(person_id)}
