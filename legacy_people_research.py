from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


# ============================================================
# LEGACY Live People Research
# ------------------------------------------------------------
# Public-web people research using Brave Search API.
#
# Environment variables needed:
#   BRAVE_SEARCH_API_KEY=your_key_here
#
# Optional:
#   BRAVE_SEARCH_COUNT=8
#
# What it does:
# - searches the public web for a person
# - returns compact no-junk results
# - can optionally save the researched person into your people table
# ============================================================


@dataclass
class ResearchSettings:
    db_path: str = str(Path(__file__).with_name("legacy.db"))
    brave_api_key: Optional[str] = os.getenv("BRAVE_SEARCH_API_KEY")
    brave_search_count: int = int(os.getenv("BRAVE_SEARCH_COUNT", "8"))
    brave_endpoint: str = "https://api.search.brave.com/res/v1/web/search"


settings = ResearchSettings()
router = APIRouter(prefix="/people", tags=["people-research"])


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


class Database:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _column_exists(self, conn: sqlite3.Connection, table_name: str, column_name: str) -> bool:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        return any(row[1] == column_name for row in rows)

    def _add_column_if_missing(self, conn: sqlite3.Connection, table_name: str, column_name: str, column_type: str) -> None:
        if not self._column_exists(conn, table_name, column_name):
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")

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

                CREATE TABLE IF NOT EXISTS people_research_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_name TEXT NOT NULL,
                    company_hint TEXT,
                    role_hint TEXT,
                    country_hint TEXT,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

            self._add_column_if_missing(conn, "people", "country", "TEXT")
            self._add_column_if_missing(conn, "people", "city", "TEXT")
            self._add_column_if_missing(conn, "people", "phone", "TEXT")
            self._add_column_if_missing(conn, "people", "email", "TEXT")
            self._add_column_if_missing(conn, "people", "website", "TEXT")
            self._add_column_if_missing(conn, "people", "linkedin_url", "TEXT")


class PersonResearchRequest(BaseModel):
    name: str = Field(..., min_length=1)
    company_hint: Optional[str] = None
    role_hint: Optional[str] = None
    country_hint: Optional[str] = None
    save_to_people: bool = False
    importance_score: int = Field(5, ge=1, le=10)
    relationship_type: Optional[str] = "public-research"


class PeopleResearchService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def _build_query(self, payload: PersonResearchRequest) -> str:
        parts = [payload.name.strip()]
        if payload.company_hint:
            parts.append(payload.company_hint.strip())
        if payload.role_hint:
            parts.append(payload.role_hint.strip())
        if payload.country_hint:
            parts.append(payload.country_hint.strip())
        return " ".join(parts)

    def _search_brave(self, query: str) -> Dict[str, Any]:
        if not settings.brave_api_key:
            raise HTTPException(
                status_code=500,
                detail="BRAVE_SEARCH_API_KEY is not set. Add it as an environment variable first.",
            )

        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "X-Subscription-Token": settings.brave_api_key,
        }
        params = {
            "q": query,
            "count": settings.brave_search_count,
            "safesearch": "moderate",
            "search_lang": "en",
            "spellcheck": 1,
        }

        response = requests.get(settings.brave_endpoint, headers=headers, params=params, timeout=30)
        if not response.ok:
            raise HTTPException(status_code=502, detail=f"Brave search failed: {response.text}")
        return response.json()

    def _extract_results(self, data: Dict[str, Any]) -> List[Dict[str, str]]:
        web_results = data.get("web", {}).get("results", [])
        cleaned: List[Dict[str, str]] = []
        for item in web_results:
            cleaned.append(
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "description": item.get("description", ""),
                    "age": item.get("age", ""),
                    "language": item.get("language", ""),
                }
            )
        return cleaned

    def _top_insights(self, payload: PersonResearchRequest, results: List[Dict[str, str]]) -> List[str]:
        insights: List[str] = []
        seen = set()
        for item in results:
            pieces = [item.get("title", "").strip(), item.get("description", "").strip()]
            text = " — ".join([p for p in pieces if p])
            if not text:
                continue
            if text.lower() in seen:
                continue
            seen.add(text.lower())
            insights.append(text)
            if len(insights) >= 5:
                break
        return insights

    def _why_it_matters(self, payload: PersonResearchRequest, results: List[Dict[str, str]]) -> str:
        if payload.company_hint and payload.role_hint:
            return f"Research focused on {payload.name} in the context of {payload.role_hint} at {payload.company_hint}."
        if payload.company_hint:
            return f"Research focused on {payload.name} in the context of {payload.company_hint}."
        if payload.role_hint:
            return f"Research focused on {payload.name} in the context of role hint: {payload.role_hint}."
        if results:
            return f"Public-web research found {len(results)} candidate sources for {payload.name}."
        return f"No public-web results found for {payload.name}."

    def _recommended_next_move(self, results: List[Dict[str, str]]) -> str:
        if not results:
            return "Tighten the search with a company, role, or country hint and search again."
        top_url = results[0].get("url")
        if top_url:
            return f"Review the top source first: {top_url}"
        return "Open the top 1-2 sources and verify identity before taking action."

    def _cache_result(self, payload: PersonResearchRequest, result: Dict[str, Any]) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO people_research_cache (query_name, company_hint, role_hint, country_hint, result_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.name,
                    payload.company_hint,
                    payload.role_hint,
                    payload.country_hint,
                    str(result),
                    now_iso(),
                ),
            )

    def _save_person_stub(self, payload: PersonResearchRequest, result: Dict[str, Any]) -> Optional[int]:
        with self.db.connect() as conn:
            existing = conn.execute(
                "SELECT id FROM people WHERE lower(name) = lower(?)",
                (payload.name.strip(),),
            ).fetchone()
            if existing:
                return int(existing["id"])

            top_source = result.get("sources", [{}])[0] if result.get("sources") else {}
            cursor = conn.execute(
                """
                INSERT INTO people (
                    name, company, role, country, location, website, linkedin_url,
                    relationship_type, importance_score, status, source, notes, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.name.strip(),
                    payload.company_hint,
                    payload.role_hint,
                    payload.country_hint,
                    payload.country_hint,
                    top_source.get("url"),
                    None,
                    payload.relationship_type,
                    payload.importance_score,
                    "active",
                    "web-research",
                    result.get("why_it_matters"),
                    now_iso(),
                    now_iso(),
                ),
            )
            return int(cursor.lastrowid)

    def research_person(self, payload: PersonResearchRequest) -> Dict[str, Any]:
        query = self._build_query(payload)
        raw = self._search_brave(query)
        results = self._extract_results(raw)

        brief = {
            "name": payload.name,
            "query_used": query,
            "why_it_matters": self._why_it_matters(payload, results),
            "top_insights": self._top_insights(payload, results),
            "recommended_next_move": self._recommended_next_move(results),
            "sources": results[:5],
            "result_count": len(results),
            "confidence": "medium" if results else "low",
        }

        self._cache_result(payload, brief)

        saved_person_id = None
        if payload.save_to_people:
            saved_person_id = self._save_person_stub(payload, brief)

        return {
            "ok": True,
            "brief": brief,
            "saved_person_id": saved_person_id,
        }


# Wiring
ndb = Database(settings.db_path)
service = PeopleResearchService(ndb)


@router.post("/research")
def research_person(payload: PersonResearchRequest) -> Dict[str, Any]:
    return service.research_person(payload)
