from __future__ import annotations

import json
import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol
from legacy_daily_briefing import router as daily_briefing_router

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from legacy_people_intelligence import router as people_router
from legacy_people_research import router as people_research_router

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None


@dataclass
class Settings:
    app_name: str = "LEGACY"
    version: str = "0.3.0"
    db_path: str = str(Path(__file__).with_name("legacy.db"))
    active_provider: str = os.getenv("LEGACY_PROVIDER", "fallback")
    owner_name: str = os.getenv("LEGACY_OWNER", "Lovemore")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-5")
    conversation_history_limit: int = 8


settings = Settings()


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
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bucket TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(bucket, key)
                );

                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    level TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    metadata TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    user_message TEXT NOT NULL,
                    legacy_response TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    context_used TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def safe_json_dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


class MemoryEngine:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save(self, bucket: str, key: str, value: Any) -> Dict[str, Any]:
        ts = now_iso()
        serialized = safe_json_dumps(value)
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO memories (bucket, key, value, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(bucket, key)
                DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (bucket, key, serialized, ts, ts),
            )
        return {"bucket": bucket, "key": key, "value": value, "updated_at": ts}

    def list_bucket(self, bucket: str, limit: int = 20) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT bucket, key, value, created_at, updated_at
                FROM memories
                WHERE bucket = ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (bucket, limit),
            ).fetchall()
        return [
            {
                "bucket": row["bucket"],
                "key": row["key"],
                "value": json.loads(row["value"]),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def get_relevant_context(self, user_message: str) -> Dict[str, Any]:
        lowered = user_message.lower()
        context: Dict[str, Any] = {
            "profile": self.list_bucket("profile", limit=10),
            "goals": self.list_bucket("goals", limit=10),
            "projects": self.list_bucket("projects", limit=10),
        }
        if "veltric" in lowered:
            context["businesses"] = self.list_bucket("businesses", limit=10)
        if "legacy" in lowered:
            context["identity"] = self.list_bucket("identity", limit=10)
        return context


class ConversationEngine:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save_turn(
        self,
        session_id: str,
        user_message: str,
        legacy_response: str,
        provider: str,
        context_used: List[str],
    ) -> Dict[str, Any]:
        ts = now_iso()
        with self.db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO conversations (session_id, user_message, legacy_response, provider, context_used, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, user_message, legacy_response, provider, safe_json_dumps(context_used), ts),
            )
        return {
            "id": cursor.lastrowid,
            "session_id": session_id,
            "user_message": user_message,
            "legacy_response": legacy_response,
            "provider": provider,
            "context_used": context_used,
            "created_at": ts,
        }

    def get_recent_turns(self, session_id: str, limit: int = 8) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, user_message, legacy_response, provider, context_used, created_at
                FROM conversations
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
        rows = list(reversed(rows))
        return [
            {
                "id": row["id"],
                "session_id": row["session_id"],
                "user_message": row["user_message"],
                "legacy_response": row["legacy_response"],
                "provider": row["provider"],
                "context_used": json.loads(row["context_used"] or "[]"),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def clear_session(self, session_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute("DELETE FROM conversations WHERE session_id = ?", (session_id,))


class Logger:
    def __init__(self, db: Database) -> None:
        self.db = db

    def log(self, level: str, event_type: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO logs (level, event_type, message, metadata, created_at) VALUES (?, ?, ?, ?, ?)",
                (level, event_type, message, safe_json_dumps(metadata or {}), now_iso()),
            )


class BrainProvider(Protocol):
    name: str

    def generate(self, prompt: str, context: Dict[str, Any]) -> str:
        ...


class FallbackBrainProvider:
    name = "fallback"

    def generate(self, prompt: str, context: Dict[str, Any]) -> str:
        return (
            f"LEGACY response to: '{prompt}'. "
            "Fallback brain is active. Conversation memory is now stored in the database."
        )


class OpenAIBrainProvider:
    name = "openai"

    def __init__(self, model: str) -> None:
        if OpenAI is None:
            raise ValueError("OpenAI package is not installed. Run: py -m pip install openai")
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY is not set.")
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def generate(self, prompt: str, context: Dict[str, Any]) -> str:
        system_message = (
            "You are LEGACY (Lovemore’s Evolutionary Guidance and Cognitive Yield), "
            "a high-performance personal intelligence system.\n\n"
            "CORE RULES:\n"
            "- No junk. No fluff. No generic advice.\n"
            "- Always prioritize what matters most.\n"
            "- Think like a strategist, not a chatbot.\n"
            "- Be concise but powerful.\n"
            "- Focus on advantage, leverage, and outcomes.\n\n"
            "RESPONSE STYLE:\n"
            "- Start with the most important insight\n"
            "- Then give 2–4 sharp supporting points\n"
            "- If relevant, suggest a clear next move\n"
            "- Avoid long explanations unless asked\n\n"
            "CONTEXT USAGE:\n"
            "- Use memory and recent conversation intelligently\n"
            "- Do not repeat everything\n"
            "- Extract only what gives an edge\n\n"
            "You exist to help Lovemore think better, move faster, and build his legacy."
        )
        context_text = json.dumps(context, ensure_ascii=False, indent=2)
        response = self.client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": system_message},
                {"role": "user", "content": f"Context:\n{context_text}\n\nPrompt:\n{prompt}"},
            ],
        )
        return response.output_text


class BrainRouter:
    def __init__(self, providers: Dict[str, BrainProvider], active_provider: str) -> None:
        self.providers = providers
        if active_provider not in providers:
            raise ValueError(f"Unknown provider: {active_provider}")
        self.active_provider = active_provider

    def run(self, task_type: str, prompt: str, context: Dict[str, Any]) -> Dict[str, Any]:
        provider = self.providers[self.active_provider]
        response = provider.generate(prompt, context)
        return {"provider": provider.name, "task_type": task_type, "response": response}


class ActionEngine:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save_note(self, content: str) -> Dict[str, Any]:
        ts = now_iso()
        with self.db.connect() as conn:
            cursor = conn.execute("INSERT INTO notes (content, created_at) VALUES (?, ?)", (content, ts))
        return {"id": cursor.lastrowid, "content": content, "created_at": ts}

    def create_task(self, title: str) -> Dict[str, Any]:
        ts = now_iso()
        with self.db.connect() as conn:
            cursor = conn.execute(
                "INSERT INTO tasks (title, status, created_at) VALUES (?, 'open', ?)",
                (title, ts),
            )
        return {"id": cursor.lastrowid, "title": title, "status": "open", "created_at": ts}

    def list_tasks(self) -> List[Dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT id, title, status, created_at FROM tasks ORDER BY id DESC LIMIT 20").fetchall()
        return [dict(row) for row in rows]


class CommandRouter:
    def classify(self, message: str) -> str:
        lowered = message.strip().lower()

        if lowered.startswith("remember ") or lowered.startswith("save this as memory"):
            return "memory_save"
        if lowered.startswith("save note:") or lowered.startswith("note:"):
            return "note_save"
        if lowered.startswith("create task:") or lowered.startswith("task:"):
            return "task_create"
        if lowered.startswith("what do you remember about"):
            return "memory_lookup"

        if lowered.startswith("brief "):
            return "person_brief"
        if lowered.startswith("research "):
            return "person_research"
        if lowered.startswith("add insight for "):
            return "person_add_insight"
        if lowered.startswith("add action for "):
            return "person_add_action"

        return "chat"


class LegacyCore:
    def __init__(
        self,
        memory: MemoryEngine,
        actions: ActionEngine,
        conversations: ConversationEngine,
        brain_router: BrainRouter,
        logger: Logger,
        command_router: CommandRouter,
    ) -> None:
        self.memory = memory
        self.actions = actions
        self.conversations = conversations
        self.brain_router = brain_router
        self.logger = logger
        self.command_router = command_router

    def _find_person_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        try:
            r = requests.get("http://127.0.0.1:8000/people", timeout=30)
            data = r.json()
            if not r.ok:
                return None

            items = data.get("items", [])
            q = name.strip().lower()

            exact = next((p for p in items if p.get("name", "").strip().lower() == q), None)
            if exact:
                return exact

            partial = next((p for p in items if q in p.get("name", "").strip().lower()), None)
            return partial
        except Exception:
            return None

    def _format_brief_text(self, brief: Dict[str, Any]) -> str:
        lines = []
        lines.append(brief.get("headline") or brief.get("name", "Unknown person"))
        lines.append("")
        lines.append(f"Why it matters: {brief.get('why_it_matters', 'No context yet.')}")

        contact = brief.get("contact") or {}
        contact_lines = []
        if contact.get("phone"):
            contact_lines.append(f"Phone: {contact['phone']}")
        if contact.get("email"):
            contact_lines.append(f"Email: {contact['email']}")
        if contact.get("website"):
            contact_lines.append(f"Website: {contact['website']}")
        if contact.get("linkedin_url"):
            contact_lines.append(f"Profile: {contact['linkedin_url']}")
        if contact.get("city") or contact.get("country"):
            place = ", ".join([p for p in [contact.get("city"), contact.get("country")] if p])
            contact_lines.append(f"Location: {place}")

        if contact_lines:
            lines.append("")
            lines.append("Contact:")
            lines.extend(contact_lines)

        top_insights = brief.get("top_insights", [])[:3]
        if top_insights:
            lines.append("")
            lines.append("Top insights:")
            for idx, item in enumerate(top_insights, start=1):
                insight_type = item.get("insight_type", "insight").capitalize()
                text = item.get("insight_text", "")
                lines.append(f"{idx}. {insight_type}: {text}")

        open_actions = brief.get("open_actions", [])[:3]
        if open_actions:
            lines.append("")
            lines.append("Open actions:")
            for idx, item in enumerate(open_actions, start=1):
                action = item.get("action_text", "")
                due = item.get("due_date")
                suffix = f" (Due: {due})" if due else ""
                lines.append(f"{idx}. {action}{suffix}")

        lines.append("")
        lines.append(f"Next move: {brief.get('next_move', 'No next move set yet.')}")
        return "\n".join(lines)

    def _handle_person_brief(self, message: str) -> Dict[str, Any]:
        name = message[len("brief "):].strip()
        if not name:
            raise HTTPException(status_code=400, detail="Use: brief <person name>")

        person = self._find_person_by_name(name)
        if not person:
            return {
                "ok": True,
                "type": "person_brief",
                "provider": "legacy-local",
                "response": f"I could not find '{name}' in your people database. Try: research {name}",
                "context_used": ["people_database"],
            }

        r = requests.get(f"http://127.0.0.1:8000/people/{person['id']}/brief", timeout=30)
        data = r.json()
        if not r.ok:
            raise HTTPException(status_code=500, detail="Could not load person brief")

        brief = data.get("brief", {})
        return {
            "ok": True,
            "type": "person_brief",
            "provider": "legacy-local",
            "response": self._format_brief_text(brief),
            "context_used": ["people_database", "people_brief"],
        }

    def _handle_person_research(self, message: str) -> Dict[str, Any]:
        raw = message[len("research "):].strip()
        if not raw:
            raise HTTPException(status_code=400, detail="Use: research <person name>")

        payload = {
            "name": raw,
            "company_hint": None,
            "role_hint": None,
            "country_hint": None,
            "save_to_people": False,
            "importance_score": 5,
            "relationship_type": "public-research",
        }

        r = requests.post("http://127.0.0.1:8000/people/research", json=payload, timeout=60)
        data = r.json()
        if not r.ok:
            raise HTTPException(status_code=500, detail=data.get("detail", "Could not research person"))

        brief = data.get("brief", {})
        lines = []
        lines.append(brief.get("name", raw))
        lines.append("")
        lines.append(brief.get("why_it_matters", "No research context available."))

        findings = brief.get("top_insights", [])[:5]
        if findings:
            lines.append("")
            lines.append("Top findings:")
            for idx, item in enumerate(findings, start=1):
                lines.append(f"{idx}. {item}")

        lines.append("")
        lines.append(f"Recommended next move: {brief.get('recommended_next_move', 'Verify the top source.')}")

        sources = brief.get("sources", [])[:3]
        if sources:
            lines.append("")
            lines.append("Sources:")
            for src in sources:
                title = src.get("title", "Source")
                url = src.get("url", "")
                lines.append(f"- {title}: {url}")

        return {
            "ok": True,
            "type": "person_research",
            "provider": "legacy-research",
            "response": "\n".join(lines),
            "context_used": ["public_web_research"],
        }

    def _handle_person_add_insight(self, message: str) -> Dict[str, Any]:
        match = re.match(r"^add insight for\s+(.+?):\s*(.+)$", message.strip(), flags=re.IGNORECASE)
        if not match:
            raise HTTPException(status_code=400, detail="Use: add insight for <person name>: <insight text>")

        name = match.group(1).strip()
        insight_text = match.group(2).strip()
        person = self._find_person_by_name(name)
        if not person:
            return {
                "ok": True,
                "type": "person_add_insight",
                "provider": "legacy-local",
                "response": f"I could not find '{name}' in your people database.",
                "context_used": ["people_database"],
            }

        payload = {
            "insight_type": "context",
            "insight_text": insight_text,
            "priority_score": 7,
        }
        r = requests.post(f"http://127.0.0.1:8000/people/{person['id']}/insights", json=payload, timeout=30)
        data = r.json()
        if not r.ok:
            raise HTTPException(status_code=500, detail=data.get("detail", "Could not add insight"))

        return {
            "ok": True,
            "type": "person_add_insight",
            "provider": "legacy-local",
            "response": f"Added insight for {person['name']}: {insight_text}",
            "context_used": ["people_database", "people_insights"],
        }

    def _handle_person_add_action(self, message: str) -> Dict[str, Any]:
        match = re.match(r"^add action for\s+(.+?):\s*(.+)$", message.strip(), flags=re.IGNORECASE)
        if not match:
            raise HTTPException(status_code=400, detail="Use: add action for <person name>: <action text>")

        name = match.group(1).strip()
        action_text = match.group(2).strip()
        person = self._find_person_by_name(name)
        if not person:
            return {
                "ok": True,
                "type": "person_add_action",
                "provider": "legacy-local",
                "response": f"I could not find '{name}' in your people database.",
                "context_used": ["people_database"],
            }

        payload = {
            "action_text": action_text,
            "due_date": None,
        }
        r = requests.post(f"http://127.0.0.1:8000/people/{person['id']}/actions", json=payload, timeout=30)
        data = r.json()
        if not r.ok:
            raise HTTPException(status_code=500, detail=data.get("detail", "Could not add action"))

        return {
            "ok": True,
            "type": "person_add_action",
            "provider": "legacy-local",
            "response": f"Added action for {person['name']}: {action_text}",
            "context_used": ["people_database", "people_actions"],
        }

    def process(self, session_id: str, message: str) -> Dict[str, Any]:
        task_type = self.command_router.classify(message)

        if task_type == "person_brief":
            return self._handle_person_brief(message)
        if task_type == "person_research":
            return self._handle_person_research(message)
        if task_type == "person_add_insight":
            return self._handle_person_add_insight(message)
        if task_type == "person_add_action":
            return self._handle_person_add_action(message)

        self.logger.log(
            "info",
            "incoming_message",
            "Message received",
            {"message": message, "task_type": task_type, "session_id": session_id},
        )

        if task_type == "memory_save":
            return self._handle_memory_save(message)
        if task_type == "memory_lookup":
            return self._handle_memory_lookup(message)
        if task_type == "note_save":
            return self._handle_note_save(message)
        if task_type == "task_create":
            return self._handle_task_create(message)

        recent_turns = self.conversations.get_recent_turns(
            session_id, limit=settings.conversation_history_limit
        )
        context = self.memory.get_relevant_context(message)
        context["recent_conversation"] = recent_turns

        result = self.brain_router.run(task_type=task_type, prompt=message, context=context)
        saved_turn = self.conversations.save_turn(
            session_id=session_id,
            user_message=message,
            legacy_response=result["response"],
            provider=result["provider"],
            context_used=list(context.keys()),
        )
        self.logger.log("info", "brain_response", "Brain response generated", {"saved_turn": saved_turn})

        return {
            "ok": True,
            "type": "chat",
            "provider": result["provider"],
            "response": result["response"],
            "context_used": list(context.keys()),
            "session_id": session_id,
        }

    def _handle_memory_save(self, message: str) -> Dict[str, Any]:
        raw = message.replace("remember", "", 1).strip()
        if ":" not in raw:
            raise HTTPException(status_code=400, detail="Use format: remember <bucket>: <value>")
        bucket, value = raw.split(":", 1)
        bucket = bucket.strip().lower().replace(" ", "_")
        value = value.strip()
        key = value[:60].lower().replace(" ", "_")
        saved = self.memory.save(bucket=bucket, key=key, value={"text": value})
        return {"ok": True, "type": "memory_save", "response": f"Saved to {bucket}: {value}", "memory": saved}

    def _handle_memory_lookup(self, message: str) -> Dict[str, Any]:
        target = message.lower().replace("what do you remember about", "", 1).strip()
        bucket = target.replace(" ", "_")
        items = self.memory.list_bucket(bucket, limit=10)
        return {
            "ok": True,
            "type": "memory_lookup",
            "bucket": bucket,
            "items": items,
            "response": f"I found {len(items)} memory item(s) in {bucket}.",
        }

    def _handle_note_save(self, message: str) -> Dict[str, Any]:
        content = message.split(":", 1)[1].strip()
        note = self.actions.save_note(content)
        return {"ok": True, "type": "note_save", "response": "Note saved.", "note": note}

    def _handle_task_create(self, message: str) -> Dict[str, Any]:
        title = message.split(":", 1)[1].strip()
        task = self.actions.create_task(title)
        return {"ok": True, "type": "task_create", "response": "Task created.", "task": task}


class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, description="Conversation/session ID")
    message: str = Field(..., min_length=1, description="User message to Legacy")


class MemoryRequest(BaseModel):
    bucket: str
    key: str
    value: Dict[str, Any]


db = Database(settings.db_path)
logger = Logger(db)
memory_engine = MemoryEngine(db)
conversation_engine = ConversationEngine(db)
action_engine = ActionEngine(db)
command_router = CommandRouter()

providers: Dict[str, BrainProvider] = {"fallback": FallbackBrainProvider()}
try:
    providers["openai"] = OpenAIBrainProvider(model=settings.openai_model)
except Exception as exc:
    logger.log("warning", "openai_provider_init_failed", str(exc), {"provider": "openai"})

active_provider = settings.active_provider if settings.active_provider in providers else "fallback"
brain_router = BrainRouter(providers=providers, active_provider=active_provider)
legacy_core = LegacyCore(
    memory=memory_engine,
    actions=action_engine,
    conversations=conversation_engine,
    brain_router=brain_router,
    logger=logger,
    command_router=command_router,
)

app = FastAPI(title=settings.app_name, version=settings.version)
app.include_router(people_router)
app.include_router(people_research_router)
app = FastAPI(title=settings.app_name, version=settings.version)
app.include_router(daily_briefing_router)


@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "app": settings.app_name,
        "version": settings.version,
        "status": "online",
        "provider": brain_router.active_provider,
        "available_providers": list(providers.keys()),
        "db": settings.db_path,
    }


@app.post("/chat")
def chat(request: ChatRequest) -> Dict[str, Any]:
    try:
        return legacy_core.process(request.session_id, request.message)
    except HTTPException:
        raise
    except Exception as exc:
        logger.log("error", "chat_error", str(exc), {"message": request.message, "session_id": request.session_id})
        raise HTTPException(status_code=500, detail=f"Legacy error: {exc}") from exc


@app.get("/conversations/{session_id}")
def get_conversations(session_id: str) -> Dict[str, Any]:
    items = conversation_engine.get_recent_turns(session_id, limit=settings.conversation_history_limit)
    return {"ok": True, "session_id": session_id, "items": items}


@app.delete("/conversations/{session_id}")
def clear_conversations(session_id: str) -> Dict[str, Any]:
    conversation_engine.clear_session(session_id)
    return {"ok": True, "session_id": session_id, "response": "Conversation cleared."}


@app.post("/memory")
def save_memory(request: MemoryRequest) -> Dict[str, Any]:
    saved = memory_engine.save(request.bucket, request.key, request.value)
    return {"ok": True, "memory": saved}


@app.get("/memory/{bucket}")
def list_memory(bucket: str) -> Dict[str, Any]:
    return {"ok": True, "bucket": bucket, "items": memory_engine.list_bucket(bucket)}


@app.get("/tasks")
def list_tasks() -> Dict[str, Any]:
    return {"ok": True, "tasks": action_engine.list_tasks()}