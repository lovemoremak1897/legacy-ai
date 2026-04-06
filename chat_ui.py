from __future__ import annotations

from typing import List
from fastapi import FastAPI
from pydantic import BaseModel


app = FastAPI(title="LEGACY Chat UI/API")


# -----------------------------
# Config / profile
# -----------------------------
LEGACY_PROFILE = """
LEGACY = Lovemore's Evolutionary Guidance and Cognitive Yield.
No junk. No fluff. Prioritize what matters most.
Be concise, strategic, practical, and useful.
""".strip()


# -----------------------------
# Request / response models
# -----------------------------
class ChatRequest(BaseModel):
    message: str
    user_id: str = "default_user"
    save_to_memory: bool = True


class ChatResponse(BaseModel):
    response: str
    memory_used: List[str]


# -----------------------------
# Simple in-memory storage
# Replace later with PostgreSQL / proper memory layer
# -----------------------------
MEMORY_STORE: dict[str, List[str]] = {}


def get_memories(user_id: str, limit: int = 5) -> List[str]:
    return MEMORY_STORE.get(user_id, [])[-limit:]


def save_memory(user_id: str, message: str) -> None:
    MEMORY_STORE.setdefault(user_id, []).append(message)


def ask_legacy(system_context: str, memories: List[str] | None = None) -> str:
    """
    Placeholder LEGACY response function.
    Replace this with your OpenAI / provider call later.
    """
    memories = memories or []

    recent = ""
    if memories:
        recent = " | Recent memory: " + " ; ".join(memories[-3:])

    return f"LEGACY received your message successfully.{recent}"


# -----------------------------
# Routes
# -----------------------------
@app.get("/")
def root():
    return {
        "app": "LEGACY",
        "status": "running",
        "message": "LEGACY is online"
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    memories = get_memories(request.user_id, limit=5)

    system_context = f"""
LEGACY PROFILE:
{LEGACY_PROFILE}

Recent Memory:
{memories}

User Message:
{request.message}
""".strip()

    reply = ask_legacy(system_context, memories=memories)

    if request.save_to_memory:
        save_memory(request.user_id, request.message)

    return {
        "response": reply,
        "memory_used": memories
    }