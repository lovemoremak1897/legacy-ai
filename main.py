import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.ai import ask_legacy
from app.budget import add_transaction, get_budget_summary, get_transactions
from app.database import init_db
from app.legacy_profile import LEGACY_PROFILE
from app.memory import get_memories, save_memory
from app.proactive import get_proactive_messages
from app.scheduler import LegacyScheduler
from app.nexus import models as nexus_models
from app.nexus.router import router as nexus_router
from app.nexus.ui import get_command_centre

# =========================
# ENV SETUP
# =========================
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "").strip()

WHATSAPP_PHONE_NUMBER_ID = (
    os.getenv("WHATSAPP_PHONE_ID")
    or os.getenv("WHATSAPP_PHONE_NUMBER_ID")
    or ""
).strip()

WHATSAPP_VERIFY_TOKEN = (
    os.getenv("VERIFY_TOKEN")
    or os.getenv("WHATSAPP_VERIFY_TOKEN")
    or "legacy_verify_token"
).strip()

app = FastAPI(title="LEGACY", version="1.3.1")

app.include_router(nexus_router)

@app.get("/nexus", include_in_schema=False)
def nexus_command_centre():
    """Serve the NEXUS Command Centre; data APIs remain key-protected."""
    return get_command_centre()

print("WHATSAPP_TOKEN loaded:", bool(WHATSAPP_TOKEN))
print("WHATSAPP_PHONE_NUMBER_ID loaded:", bool(WHATSAPP_PHONE_NUMBER_ID))
print("WHATSAPP_VERIFY_TOKEN loaded:", bool(WHATSAPP_VERIFY_TOKEN))


# =========================
# DATA STORAGE
# =========================
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
RUNTIME_FILE = DATA_DIR / "runtime.json"


# =========================
# RUNTIME STORE
# =========================
def _empty_runtime() -> dict:
    return {
        "tasks": [],
        "reminders": [],
        "jobs": [],
        "logs": [],
        "proactive_users": [],
        "proactive_runs": [],
        "budget_goals": [],
        "processed_incoming_messages": [],
    }


def load_runtime() -> dict:
    if not RUNTIME_FILE.exists():
        return _empty_runtime()

    try:
        data = json.loads(RUNTIME_FILE.read_text(encoding="utf-8"))
        data.setdefault("tasks", [])
        data.setdefault("reminders", [])
        data.setdefault("jobs", [])
        data.setdefault("logs", [])
        data.setdefault("proactive_users", [])
        data.setdefault("proactive_runs", [])
        data.setdefault("budget_goals", [])
        data.setdefault("processed_incoming_messages", [])
        return data
    except Exception:
        return _empty_runtime()


def save_runtime(data: dict) -> None:
    RUNTIME_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def log_event(user_id: str, event: str, detail: str) -> None:
    data = load_runtime()
    data.setdefault("logs", []).append(
        {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "event": event,
            "detail": detail,
            "time": datetime.utcnow().isoformat(),
        }
    )
    save_runtime(data)


def has_processed_message(message_id: Optional[str]) -> bool:
    if not message_id:
        return False
    data = load_runtime()
    return message_id in data.get("processed_incoming_messages", [])


def mark_message_processed(message_id: Optional[str]) -> None:
    if not message_id:
        return

    data = load_runtime()
    processed = data.setdefault("processed_incoming_messages", [])

    if message_id in processed:
        return

    processed.append(message_id)

    # prevent runtime.json from growing forever
    if len(processed) > 2000:
        data["processed_incoming_messages"] = processed[-2000:]

    save_runtime(data)


# =========================
# TASK / REMINDER HELPERS
# =========================
def create_task_item(
    user_id: str,
    title: str,
    due_date: Optional[str] = None,
    priority: str = "normal",
) -> dict:
    data = load_runtime()
    task = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "title": title,
        "status": "pending",
        "priority": priority,
        "due_date": due_date,
        "created_at": datetime.utcnow().isoformat(),
    }
    data.setdefault("tasks", []).append(task)
    save_runtime(data)
    return task


def list_tasks(user_id: str, status: Optional[str] = None) -> list:
    data = load_runtime()
    tasks = [t for t in data.get("tasks", []) if t.get("user_id") == user_id]
    if status:
        tasks = [t for t in tasks if t.get("status") == status]
    return tasks


def complete_task_item(user_id: str, task_id: str) -> Optional[dict]:
    data = load_runtime()
    for task in data.get("tasks", []):
        if task.get("id") == task_id and task.get("user_id") == user_id:
            task["status"] = "done"
            task["completed_at"] = datetime.utcnow().isoformat()
            save_runtime(data)
            return task
    return None


def create_reminder_item(user_id: str, text: str, when: Optional[str] = None) -> dict:
    data = load_runtime()
    reminder = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "text": text,
        "when": when,
        "status": "active",
        "created_at": datetime.utcnow().isoformat(),
    }
    data.setdefault("reminders", []).append(reminder)
    save_runtime(data)
    return reminder


def list_reminders(user_id: str) -> list:
    data = load_runtime()
    return [r for r in data.get("reminders", []) if r.get("user_id") == user_id]


# =========================
# JOB HELPERS
# =========================
def create_job_item(
    user_id: str,
    title: str,
    company: str = "",
    location: str = "",
    link: str = "",
    status: str = "identified",
) -> dict:
    data = load_runtime()
    job = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "title": title,
        "company": company,
        "location": location,
        "link": link,
        "status": status,
        "created_at": datetime.utcnow().isoformat(),
    }
    data.setdefault("jobs", []).append(job)
    save_runtime(data)
    return job


def list_jobs(user_id: str, status: Optional[str] = None) -> list:
    data = load_runtime()
    jobs = [j for j in data.get("jobs", []) if j.get("user_id") == user_id]
    if status:
        jobs = [j for j in jobs if j.get("status") == status]
    return jobs


# =========================
# BUDGET GOAL HELPERS
# =========================
def create_budget_goal(
    user_id: str,
    name: str,
    target_amount: float,
    monthly_target: float = 0.0,
    account_type: str = "personal",
) -> dict:
    data = load_runtime()
    goal = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "name": name,
        "target_amount": float(target_amount),
        "monthly_target": float(monthly_target),
        "account_type": account_type,
        "created_at": datetime.utcnow().isoformat(),
    }
    data.setdefault("budget_goals", []).append(goal)
    save_runtime(data)
    return goal


def list_budget_goals(user_id: str, account_type: Optional[str] = None) -> list:
    data = load_runtime()
    goals = [g for g in data.get("budget_goals", []) if g.get("user_id") == user_id]
    if account_type:
        goals = [g for g in goals if g.get("account_type") == account_type]
    return goals


def safe_get_transactions(user_id: str, account_type: Optional[str] = None) -> list:
    try:
        if account_type is not None:
            txs = get_transactions(user_id, account_type=account_type)
        else:
            txs = get_transactions(user_id)
    except TypeError:
        txs = get_transactions(user_id)
    except Exception:
        txs = []
    return txs or []


def calculate_budget_summary(user_id: str, account_type: Optional[str] = None) -> dict:
    try:
        return get_budget_summary(user_id, account_type=account_type)
    except Exception:
        transactions = safe_get_transactions(user_id, account_type=account_type)

        income_total = 0.0
        expense_total = 0.0
        saving_total = 0.0
        by_category = {}

        for tx in transactions:
            tx_type = str(tx.get("tx_type") or tx.get("type") or "").lower().strip()
            category = str(tx.get("category") or "general").strip()
            amount_raw = tx.get("amount", 0)

            try:
                amount = float(amount_raw)
            except (TypeError, ValueError):
                amount = 0.0

            if tx_type == "income":
                income_total += amount
            elif tx_type == "expense":
                expense_total += amount
            elif tx_type in {"saving", "savings"}:
                saving_total += amount

            if category not in by_category:
                by_category[category] = {"income": 0.0, "expense": 0.0, "saving": 0.0}

            if tx_type == "income":
                by_category[category]["income"] += amount
            elif tx_type == "expense":
                by_category[category]["expense"] += amount
            elif tx_type in {"saving", "savings"}:
                by_category[category]["saving"] += amount

        net_cashflow = income_total - expense_total
        available_balance = income_total - expense_total - saving_total

        expense_categories = sorted(
            [
                {"category": category, "total": values["expense"]}
                for category, values in by_category.items()
                if values["expense"] > 0
            ],
            key=lambda x: x["total"],
            reverse=True,
        )[:5]

        return {
            "account_type": account_type or "all",
            "transaction_count": len(transactions),
            "income": round(income_total, 2),
            "expenses": round(expense_total, 2),
            "savings": round(saving_total, 2),
            "net_cashflow": round(net_cashflow, 2),
            "available_balance": round(available_balance, 2),
            "expense_categories": expense_categories,
        }


# =========================
# WHATSAPP SEND
# =========================
def send_whatsapp_text(to: str, message: str) -> dict:
    if not WHATSAPP_TOKEN:
        raise RuntimeError("WHATSAPP_TOKEN is not configured")
    if not WHATSAPP_PHONE_NUMBER_ID:
        raise RuntimeError("WHATSAPP_PHONE_NUMBER_ID is not configured")

    url = f"https://graph.facebook.com/v23.0/{WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": message},
    }

    response = requests.post(url, headers=headers, json=payload, timeout=30)
    print("WA STATUS:", response.status_code)
    print("WA RESPONSE:", response.text)
    response.raise_for_status()
    return response.json()


# =========================
# PROACTIVE USER HELPERS
# =========================
def register_user(user_id: str, number: str) -> dict:
    data = load_runtime()
    users = data.setdefault("proactive_users", [])

    for user in users:
        if user.get("user_id") == user_id:
            user["number"] = number
            user["enabled"] = True
            user["updated_at"] = datetime.utcnow().isoformat()
            save_runtime(data)
            return user

    user = {
        "user_id": user_id,
        "number": number,
        "enabled": True,
        "created_at": datetime.utcnow().isoformat(),
    }
    users.append(user)
    save_runtime(data)
    return user


def disable_user(user_id: str) -> Optional[dict]:
    data = load_runtime()
    for user in data.get("proactive_users", []):
        if user.get("user_id") == user_id:
            user["enabled"] = False
            user["updated_at"] = datetime.utcnow().isoformat()
            save_runtime(data)
            return user
    return None


def list_proactive_users() -> list:
    data = load_runtime()
    return data.get("proactive_users", [])


# =========================
# PARSERS FOR SMART COMMANDS
# =========================
def parse_money_command(text: str) -> Optional[dict]:
    original = text.strip()
    lower = original.lower().strip()

    patterns = [
        ("expense", r"^(?:spent|spend)\s+(\d+(?:\.\d+)?)\s+(.+)$"),
        ("expense", r"^i\s+spent\s+(\d+(?:\.\d+)?)\s+(?:on\s+)?(.+)$"),
        ("expense", r"^expense\s+(\d+(?:\.\d+)?)\s+(.+)$"),
        ("income", r"^(?:income|earned|earn|received)\s+(\d+(?:\.\d+)?)\s+(.+)$"),
        ("income", r"^i\s+(?:earned|received|made)\s+(\d+(?:\.\d+)?)\s+(?:from\s+)?(.+)$"),
        ("saving", r"^(?:save|saved|saving)\s+(\d+(?:\.\d+)?)\s+(.+)$"),
        ("saving", r"^save\s+(\d+(?:\.\d+)?)\s+(?:for\s+)?(.+)$"),
        ("saving", r"^i\s+saved\s+(\d+(?:\.\d+)?)\s+(?:for\s+)?(.+)$"),
    ]

    for kind, pattern in patterns:
        match = re.match(pattern, lower, flags=re.IGNORECASE)
        if match:
            amount = float(match.group(1))
            category = match.group(2).strip()
            category = re.sub(r"^(on|for|from)\s+", "", category, flags=re.IGNORECASE).strip()
            return {
                "kind": kind,
                "amount": amount,
                "category": category or "general",
                "note": original,
            }

    return None


def parse_memory_command(text: str) -> Optional[str]:
    original = text.strip()

    patterns = [
        r"^remember\s+(.+)$",
        r"^note\s+that\s+(.+)$",
        r"^save\s+this\s+to\s+memory\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.match(pattern, original, flags=re.IGNORECASE)
        if match:
            content = match.group(1).strip()
            return content if content else None

    return None


def parse_reminder_command(text: str) -> Optional[dict]:
    original = text.strip()

    patterns = [
        r"^remind\s+me\s+to\s+(.+)$",
        r"^remind\s+(.+)$",
        r"^set\s+a\s+reminder\s+to\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.match(pattern, original, flags=re.IGNORECASE)
        if match:
            content = match.group(1).strip()
            if content:
                return {"text": content, "when": None}
    return None


def parse_task_command(text: str) -> Optional[str]:
    original = text.strip()

    patterns = [
        r"^task\s+(.+)$",
        r"^add\s+task\s+(.+)$",
        r"^create\s+task\s+(.+)$",
        r"^todo\s+(.+)$",
        r"^to\s*do\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.match(pattern, original, flags=re.IGNORECASE)
        if match:
            title = match.group(1).strip()
            return title if title else None

    return None


def parse_job_command(text: str) -> Optional[str]:
    original = text.strip()

    patterns = [
        r"^job\s+add\s+(.+)$",
        r"^add\s+job\s+(.+)$",
        r"^save\s+job\s+(.+)$",
    ]

    for pattern in patterns:
        match = re.match(pattern, original, flags=re.IGNORECASE)
        if match:
            title = match.group(1).strip()
            return title if title else None

    return None


# =========================
# PYDANTIC MODELS
# =========================
class ChatRequest(BaseModel):
    user_id: str
    message: str
    save_to_memory: bool = False
    message_id: Optional[str] = None


class MemoryCreateRequest(BaseModel):
    user_id: str
    content: str


class TaskCreateRequest(BaseModel):
    user_id: str
    title: str
    due_date: Optional[str] = None
    priority: str = "normal"


class ReminderCreateRequest(BaseModel):
    user_id: str
    text: str
    when: Optional[str] = None


class JobCreateRequest(BaseModel):
    user_id: str
    title: str
    company: str = ""
    location: str = ""
    link: str = ""
    status: str = "identified"


class BudgetEntryRequest(BaseModel):
    user_id: str
    account_type: str = "personal"
    tx_type: str = Field(..., description="income, expense, or saving")
    category: str
    amount: float
    note: str = ""


class BudgetGoalRequest(BaseModel):
    user_id: str
    name: str
    target_amount: float
    monthly_target: float = 0.0
    account_type: str = "personal"


class WhatsAppSendRequest(BaseModel):
    to: str
    message: str


class ProactiveRegisterRequest(BaseModel):
    user_id: str
    whatsapp_number: str


class ProactiveStatusRequest(BaseModel):
    user_id: str
    enabled: bool


# =========================
# BASIC ROUTES
# =========================
@app.get("/")
def home():
    return {
        "message": "LEGACY ONLINE",
        "version": "1.3.1",
        "time": datetime.utcnow().isoformat(),
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "whatsapp_token_loaded": bool(WHATSAPP_TOKEN),
        "whatsapp_phone_id_loaded": bool(WHATSAPP_PHONE_NUMBER_ID),
    }


@app.post("/memory")
def create_memory(request: MemoryCreateRequest):
    save_memory(request.user_id, request.content)
    log_event(request.user_id, "memory_saved_api", request.content)
    return {"message": "Memory saved", "user_id": request.user_id, "content": request.content}


@app.get("/memory/{user_id}")
def memory_list(user_id: str, limit: int = Query(default=20)):
    memories = get_memories(user_id, limit=limit)
    return {"memories": memories}


@app.post("/tasks")
def create_task_route(request: TaskCreateRequest):
    task = create_task_item(
        user_id=request.user_id,
        title=request.title,
        due_date=request.due_date,
        priority=request.priority,
    )
    log_event(request.user_id, "task_created_api", request.title)
    return {"message": "Task created", "task": task}


@app.get("/tasks/{user_id}")
def tasks_list_route(user_id: str, status: Optional[str] = Query(default=None)):
    return {"tasks": list_tasks(user_id, status=status)}


@app.post("/tasks/{user_id}/{task_id}/complete")
def complete_task_route(user_id: str, task_id: str):
    task = complete_task_item(user_id, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    log_event(user_id, "task_completed_api", task_id)
    return {"message": "Task completed", "task": task}


@app.post("/reminders")
def create_reminder_route(request: ReminderCreateRequest):
    reminder = create_reminder_item(
        user_id=request.user_id,
        text=request.text,
        when=request.when,
    )
    log_event(request.user_id, "reminder_created_api", request.text)
    return {"message": "Reminder created", "reminder": reminder}


@app.get("/reminders/{user_id}")
def reminders_list_route(user_id: str):
    return {"reminders": list_reminders(user_id)}


@app.post("/jobs")
def create_job_route(request: JobCreateRequest):
    job = create_job_item(
        user_id=request.user_id,
        title=request.title,
        company=request.company,
        location=request.location,
        link=request.link,
        status=request.status,
    )
    log_event(request.user_id, "job_created_api", request.title)
    return {"message": "Job created", "job": job}


@app.get("/jobs/{user_id}")
def jobs_list_route(user_id: str, status: Optional[str] = Query(default=None)):
    return {"jobs": list_jobs(user_id, status=status)}


@app.post("/chat")
def chat(req: ChatRequest):
    text = req.message.strip()
    user_id = req.user_id
    message_id = (req.message_id or "").strip()

    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    if message_id and has_processed_message(message_id):
        return {"response": "", "action": "duplicate_ignored"}

    if message_id:
        mark_message_processed(message_id)

    memory_content = parse_memory_command(text)
    if memory_content:
        save_memory(user_id, memory_content)
        log_event(user_id, "memory_saved_from_chat", memory_content)
        return {"response": f"Noted. I will remember: {memory_content}", "action": "memory_saved"}

    reminder = parse_reminder_command(text)
    if reminder:
        reminder_item = create_reminder_item(user_id=user_id, text=reminder["text"], when=reminder["when"])
        log_event(user_id, "reminder_created_from_chat", reminder_item["text"])
        return {"response": f"Reminder created: {reminder_item['text']}", "action": "reminder_created"}

    task_title = parse_task_command(text)
    if task_title:
        task = create_task_item(user_id=user_id, title=task_title)
        log_event(user_id, "task_created_from_chat", task_title)
        return {"response": f"Task created: {task['title']}", "action": "task_created"}

    job_title = parse_job_command(text)
    if job_title:
        job = create_job_item(user_id=user_id, title=job_title)
        log_event(user_id, "job_created_from_chat", job_title)
        return {"response": f"Job saved: {job['title']}", "action": "job_saved"}

    money = parse_money_command(text)
    if money:
        add_transaction(
            user_id=user_id,
            account_type="personal",
            tx_type=money["kind"],
            category=money["category"],
            amount=money["amount"],
            note=money["note"],
        )

        log_event(user_id, f"{money['kind']}_logged_from_chat", money["note"])

        if money["kind"] == "expense":
            response = f"Expense logged: {money['amount']} on {money['category']}"
        elif money["kind"] == "income":
            response = f"Income logged: {money['amount']} from {money['category']}"
        else:
            response = f"Savings logged: {money['amount']} towards {money['category']}"

        return {"response": response, "action": "budget_logged"}

    memories = get_memories(user_id, limit=5)

    context = f"""LEGACY PROFILE:
{LEGACY_PROFILE}

RECENT MEMORY:
{memories}

USER MESSAGE:
{text}
"""

    reply = ask_legacy(context, memories=memories)

    if req.save_to_memory:
        save_memory(user_id, text)
        log_event(user_id, "memory_saved_from_chat_flag", text)

    log_event(user_id, "chat", text)
    return {"response": reply, "memory_used": memories}


# =========================
# SIMPLE BUDGET ROUTES
# =========================
@app.post("/budget/entry")
def budget_add_entry(request: BudgetEntryRequest):
    tx_type = request.tx_type.lower().strip()
    if tx_type not in {"income", "expense", "saving", "savings"}:
        raise HTTPException(status_code=400, detail="tx_type must be income, expense, or saving")

    entry = add_transaction(
        user_id=request.user_id,
        account_type=request.account_type,
        tx_type=tx_type,
        category=request.category,
        amount=request.amount,
        note=request.note,
    )

    log_event(request.user_id, "budget_entry_created_api", f"{tx_type}:{request.amount}:{request.category}")
    return {
        "message": "Budget entry saved",
        "entry": entry,
    }


@app.get("/budget/transactions/{user_id}")
def budget_transactions(user_id: str, account_type: Optional[str] = Query(default=None)):
    transactions = safe_get_transactions(user_id, account_type=account_type)
    return {"transactions": transactions}


@app.get("/budget/summary/{user_id}")
def budget_summary(user_id: str, account_type: Optional[str] = Query(default=None)):
    summary = calculate_budget_summary(user_id, account_type=account_type)
    return {"summary": summary}


@app.post("/budget/goal")
def budget_goal_create(request: BudgetGoalRequest):
    goal = create_budget_goal(
        user_id=request.user_id,
        name=request.name,
        target_amount=request.target_amount,
        monthly_target=request.monthly_target,
        account_type=request.account_type,
    )
    log_event(request.user_id, "budget_goal_created_api", request.name)
    return {"message": "Budget goal created", "goal": goal}


@app.get("/budget/goals/{user_id}")
def budget_goals_list(user_id: str, account_type: Optional[str] = Query(default=None)):
    goals = list_budget_goals(user_id, account_type=account_type)

    summary = calculate_budget_summary(user_id, account_type=account_type)
    saving_total = float(summary.get("savings", 0.0))

    enriched_goals = []
    for goal in goals:
        target_amount = float(goal.get("target_amount", 0.0))
        progress_pct = 0.0
        if target_amount > 0:
            progress_pct = round((saving_total / target_amount) * 100, 2)

        remaining_amount = round(max(target_amount - saving_total, 0.0), 2)

        enriched_goals.append(
            {
                **goal,
                "saved_so_far_reference": round(saving_total, 2),
                "remaining_amount": remaining_amount,
                "progress_percent": progress_pct,
            }
        )

    return {"goals": enriched_goals}


# =========================
# DAILY BRIEFING
# =========================
@app.get("/briefing/daily/{user_id}")
def daily_briefing(user_id: str):
    pending_tasks = list_tasks(user_id, status="pending")
    reminders = list_reminders(user_id)
    jobs = list_jobs(user_id)
    memories = get_memories(user_id, limit=5)
    budget = calculate_budget_summary(user_id, account_type="personal")
    goals = list_budget_goals(user_id, account_type="personal")

    top_priorities = []
    alerts = []

    for task in pending_tasks[:3]:
        top_priorities.append(f"Task: {task.get('title', '')}")

    for reminder in reminders[:2]:
        top_priorities.append(f"Reminder: {reminder.get('text', '')}")

    expenses = float(budget.get("expenses", 0.0))
    income = float(budget.get("income", 0.0))
    savings = float(budget.get("savings", 0.0))

    if expenses > income and income > 0:
        alerts.append("Expenses are higher than income.")
    if savings <= 0:
        alerts.append("No savings recorded yet.")
    if not pending_tasks:
        alerts.append("No pending tasks recorded.")
    if not goals:
        alerts.append("No savings goals set.")

    return {
        "date": datetime.utcnow().date().isoformat(),
        "user_id": user_id,
        "top_priorities": top_priorities[:5],
        "alerts": alerts,
        "summary": {
            "pending_tasks_count": len(pending_tasks),
            "reminders_count": len(reminders),
            "jobs_count": len(jobs),
            "recent_memory_count": len(memories),
        },
        "budget": budget,
        "recent_memories": memories,
        "tracked_goals": goals,
    }


# =========================
# PROACTIVE ROUTES
# =========================
@app.post("/proactive/register")
def proactive_register(request: ProactiveRegisterRequest):
    user = register_user(request.user_id, request.whatsapp_number)
    log_event(request.user_id, "proactive_registered", request.whatsapp_number)
    return {"message": "Proactive mode registered", "user": user}


@app.get("/proactive/users")
def proactive_users():
    return {"users": list_proactive_users()}


@app.post("/proactive/status")
def proactive_status(request: ProactiveStatusRequest):
    if request.enabled:
        existing = None
        for user in list_proactive_users():
            if user.get("user_id") == request.user_id:
                existing = user
                break

        if not existing:
            raise HTTPException(status_code=404, detail="Proactive user not found")

        user = register_user(request.user_id, existing.get("number", request.user_id))
    else:
        user = disable_user(request.user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Proactive user not found")

    log_event(request.user_id, "proactive_status_changed", str(request.enabled))
    return {"message": "Proactive status updated", "user": user}


@app.post("/proactive/run")
def proactive_run(user_id: str, mode: str):
    mode = mode.lower().strip()
    if mode not in {"morning", "midday", "evening"}:
        raise HTTPException(status_code=400, detail="mode must be morning, midday, or evening")

    runtime_data = load_runtime()
    messages = get_proactive_messages(user_id, runtime_data, mode)

    target_number = user_id
    for user in runtime_data.get("proactive_users", []):
        if user.get("user_id") == user_id and user.get("number"):
            target_number = user["number"]
            break

    sent = 0
    sent_messages = []
    for message in messages:
        send_whatsapp_text(target_number, message)
        sent += 1
        sent_messages.append(message)

    log_event(user_id, "proactive_manual_run", mode)
    return {"mode": mode, "messages_sent": sent, "messages": sent_messages}


# =========================
# WHATSAPP TEST SEND
# =========================
@app.post("/whatsapp/send")
def whatsapp_send(request: WhatsAppSendRequest):
    try:
        result = send_whatsapp_text(request.to, request.message)
        return {"status": "sent", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# WHATSAPP WEBHOOK VERIFY
# =========================
@app.get("/whatsapp/webhook")
def verify_whatsapp_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == WHATSAPP_VERIFY_TOKEN:
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


# =========================
# WHATSAPP WEBHOOK RECEIVE
# =========================
@app.post("/whatsapp/webhook")
async def whatsapp_webhook(request: Request):
    body = await request.json()

    try:
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])

                for msg in messages:
                    msg_id = msg.get("id")
                    msg_type = msg.get("type")

                    if msg_type != "text":
                        if msg_id:
                            mark_message_processed(msg_id)
                        continue

                    if has_processed_message(msg_id):
                        print(f"Skipping duplicate WhatsApp message: {msg_id}")
                        continue

                    number = msg.get("from")
                    text = msg.get("text", {}).get("body", "").strip()

                    if not number or not text:
                        mark_message_processed(msg_id)
                        continue

                    user_id = number
                    text_lower = text.lower().strip()

                    if text_lower == "proactive on":
                        register_user(user_id, number)
                        log_event(user_id, "proactive_enabled_whatsapp", number)
                        send_whatsapp_text(number, "LEGACY proactive mode ON")
                        mark_message_processed(msg_id)
                        continue

                    if text_lower == "proactive off":
                        disable_user(user_id)
                        log_event(user_id, "proactive_disabled_whatsapp", number)
                        send_whatsapp_text(number, "LEGACY proactive mode OFF")
                        mark_message_processed(msg_id)
                        continue

                    if text_lower in {"morning brief", "morning briefing"}:
                        msgs = get_proactive_messages(user_id, load_runtime(), "morning")
                        for item in msgs:
                            send_whatsapp_text(number, item)
                        mark_message_processed(msg_id)
                        continue

                    if text_lower in {"midday check", "midday review"}:
                        msgs = get_proactive_messages(user_id, load_runtime(), "midday")
                        for item in msgs:
                            send_whatsapp_text(number, item)
                        mark_message_processed(msg_id)
                        continue

                    if text_lower in {"evening review", "evening brief", "night review"}:
                        msgs = get_proactive_messages(user_id, load_runtime(), "evening")
                        for item in msgs:
                            send_whatsapp_text(number, item)
                        mark_message_processed(msg_id)
                        continue

                    if text_lower in {"commands", "help", "menu"}:
                        help_text = (
                            "LEGACY COMMANDS\n\n"
                            "proactive on\n"
                            "proactive off\n"
                            "morning brief\n"
                            "midday check\n"
                            "evening review\n"
                            "remember call AGS tomorrow\n"
                            "remind me to call AGS tomorrow\n"
                            "task follow up AGS\n"
                            "spent 20 fuel\n"
                            "i spent 20 on fuel\n"
                            "income 100 consulting\n"
                            "i earned 100 from consulting\n"
                            "save 50 car\n"
                            "job add Oracle DBA role\n"
                            "tasks\n"
                            "reminders\n"
                            "jobs"
                        )
                        send_whatsapp_text(number, help_text)
                        mark_message_processed(msg_id)
                        continue

                    if text_lower == "tasks":
                        tasks = list_tasks(user_id, status="pending")
                        if not tasks:
                            send_whatsapp_text(number, "No pending tasks.")
                        else:
                            lines = ["PENDING TASKS", ""]
                            for task in tasks[:10]:
                                lines.append(f"- {task.get('title', '')}")
                            send_whatsapp_text(number, "\n".join(lines))
                        mark_message_processed(msg_id)
                        continue

                    if text_lower == "reminders":
                        reminders = list_reminders(user_id)
                        if not reminders:
                            send_whatsapp_text(number, "No active reminders.")
                        else:
                            lines = ["ACTIVE REMINDERS", ""]
                            for reminder in reminders[:10]:
                                lines.append(f"- {reminder.get('text', '')}")
                            send_whatsapp_text(number, "\n".join(lines))
                        mark_message_processed(msg_id)
                        continue

                    if text_lower == "jobs":
                        jobs = list_jobs(user_id)
                        if not jobs:
                            send_whatsapp_text(number, "No tracked jobs.")
                        else:
                            lines = ["TRACKED JOBS", ""]
                            for job in jobs[:10]:
                                lines.append(
                                    f"- {job.get('title', '')} | {job.get('company', '')} | {job.get('status', '')}"
                                )
                            send_whatsapp_text(number, "\n".join(lines))
                        mark_message_processed(msg_id)
                        continue

                    memory_content = parse_memory_command(text)
                    if memory_content:
                        save_memory(user_id, memory_content)
                        log_event(user_id, "memory_saved_whatsapp", memory_content)
                        send_whatsapp_text(number, f"Noted. I will remember: {memory_content}")
                        mark_message_processed(msg_id)
                        continue

                    reminder = parse_reminder_command(text)
                    if reminder:
                        reminder_item = create_reminder_item(
                            user_id=user_id,
                            text=reminder["text"],
                            when=reminder["when"],
                        )
                        log_event(user_id, "reminder_created_whatsapp", reminder_item["text"])
                        send_whatsapp_text(number, f"Reminder created: {reminder_item['text']}")
                        mark_message_processed(msg_id)
                        continue

                    task_title = parse_task_command(text)
                    if task_title:
                        task = create_task_item(user_id=user_id, title=task_title)
                        log_event(user_id, "task_created_whatsapp", task_title)
                        send_whatsapp_text(number, f"Task created: {task['title']}")
                        mark_message_processed(msg_id)
                        continue

                    job_title = parse_job_command(text)
                    if job_title:
                        job = create_job_item(user_id=user_id, title=job_title)
                        log_event(user_id, "job_saved_whatsapp", job_title)
                        send_whatsapp_text(number, f"Job saved: {job['title']}")
                        mark_message_processed(msg_id)
                        continue

                    money = parse_money_command(text)
                    if money:
                        add_transaction(
                            user_id=user_id,
                            account_type="personal",
                            tx_type=money["kind"],
                            category=money["category"],
                            amount=money["amount"],
                            note=money["note"],
                        )

                        log_event(user_id, f"{money['kind']}_logged_whatsapp", money["note"])

                        if money["kind"] == "expense":
                            send_whatsapp_text(
                                number,
                                f"Expense logged: {money['amount']} on {money['category']}",
                            )
                        elif money["kind"] == "income":
                            send_whatsapp_text(
                                number,
                                f"Income logged: {money['amount']} from {money['category']}",
                            )
                        else:
                            send_whatsapp_text(
                                number,
                                f"Savings logged: {money['amount']} towards {money['category']}",
                            )

                        mark_message_processed(msg_id)
                        continue

                    memories = get_memories(user_id, limit=5)

                    context = f"""LEGACY PROFILE:
{LEGACY_PROFILE}

RECENT MEMORY:
{memories}

USER MESSAGE:
{text}
"""

                    reply = ask_legacy(context, memories=memories)
                    log_event(user_id, "whatsapp_chat", text)
                    send_whatsapp_text(number, reply)
                    mark_message_processed(msg_id)

        return {"status": "ok"}

    except Exception as e:
        print("WEBHOOK ERROR:", repr(e))
        return {"status": "error_logged", "detail": str(e)}


# =========================
# START SCHEDULER
# =========================
scheduler = LegacyScheduler(
    load_runtime=load_runtime,
    save_runtime=save_runtime,
    send_whatsapp_text=send_whatsapp_text,
    log_event=log_event,
)


@app.on_event("startup")
def start_scheduler():
    print("Initializing LEGACY database.")
    init_db()
    print("Database ready")
    scheduler.start()
