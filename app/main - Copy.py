from fastapi import FastAPI, Query, Request, HTTPException
from pydantic import BaseModel, field_validator
from datetime import datetime, timedelta
import os
import json
import uuid
from pathlib import Path
import requests

from app.ai import ask_legacy
from app.memory import save_memory, get_memories
from app.budget import (
    add_transaction,
    get_transactions,
    get_budget_summary,
    get_full_financial_overview,
)
from app.goals import create_goal, add_to_goal, get_goals
from app.planner import build_savings_plan
from app.briefing import generate_briefing

app = FastAPI()

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "legacy_verify_token")

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
RUNTIME_FILE = DATA_DIR / "legacy_runtime.json"


# =========================
# SIMPLE JSON RUNTIME STORE
# =========================

def load_runtime() -> dict:
    if not RUNTIME_FILE.exists():
        return {
            "tasks": [],
            "reminders": [],
            "briefs": [],
            "jobs": [],
            "logs": []
        }
    try:
        return json.loads(RUNTIME_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {
            "tasks": [],
            "reminders": [],
            "briefs": [],
            "jobs": [],
            "logs": []
        }


def save_runtime(data: dict) -> None:
    RUNTIME_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def log_event(user_id: str, event_type: str, detail: str) -> None:
    data = load_runtime()
    data["logs"].append({
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "event_type": event_type,
        "detail": detail,
        "created_at": datetime.utcnow().isoformat()
    })
    save_runtime(data)


# =========================
# HELPERS
# =========================

def send_whatsapp_text(to_number: str, message: str) -> dict:
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_NUMBER_ID:
        raise RuntimeError("WHATSAPP_TOKEN or WHATSAPP_PHONE_NUMBER_ID not configured")

    url = f"https://graph.facebook.com/v23.0/{WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": message},
    }

    response = requests.post(url, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    return response.json()


def validate_account_type(value: str) -> str:
    value = value.lower().strip()
    if value not in {"business", "personal"}:
        raise ValueError("account_type must be 'business' or 'personal'")
    return value


def validate_tx_type(value: str) -> str:
    value = value.lower().strip()
    if value not in {"income", "expense", "saving"}:
        raise ValueError("type must be 'income', 'expense', or 'saving'")
    return value


def create_task_item(user_id: str, title: str, due_date: str | None = None, priority: str = "normal") -> dict:
    data = load_runtime()
    task = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "title": title,
        "status": "pending",
        "priority": priority,
        "due_date": due_date,
        "created_at": datetime.utcnow().isoformat()
    }
    data["tasks"].append(task)
    save_runtime(data)
    log_event(user_id, "task_created", title)
    return task


def list_tasks(user_id: str, status: str | None = None) -> list:
    data = load_runtime()
    tasks = [t for t in data["tasks"] if t["user_id"] == user_id]
    if status:
        tasks = [t for t in tasks if t["status"] == status]
    return tasks


def complete_task_item(user_id: str, task_id: str) -> dict | None:
    data = load_runtime()
    for task in data["tasks"]:
        if task["id"] == task_id and task["user_id"] == user_id:
            task["status"] = "done"
            task["completed_at"] = datetime.utcnow().isoformat()
            save_runtime(data)
            log_event(user_id, "task_completed", task["title"])
            return task
    return None


def create_reminder_item(user_id: str, text: str, when: str | None = None) -> dict:
    data = load_runtime()
    reminder = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "text": text,
        "when": when,
        "status": "active",
        "created_at": datetime.utcnow().isoformat()
    }
    data["reminders"].append(reminder)
    save_runtime(data)
    log_event(user_id, "reminder_created", text)
    return reminder


def list_reminders(user_id: str) -> list:
    data = load_runtime()
    return [r for r in data["reminders"] if r["user_id"] == user_id]


def create_brief_item(user_id: str, brief_type: str, subject: str, content: str) -> dict:
    data = load_runtime()
    brief = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "brief_type": brief_type,
        "subject": subject,
        "content": content,
        "created_at": datetime.utcnow().isoformat()
    }
    data["briefs"].append(brief)
    save_runtime(data)
    log_event(user_id, "brief_created", f"{brief_type}: {subject}")
    return brief


def list_briefs(user_id: str, brief_type: str | None = None) -> list:
    data = load_runtime()
    briefs = [b for b in data["briefs"] if b["user_id"] == user_id]
    if brief_type:
        briefs = [b for b in briefs if b["brief_type"] == brief_type]
    return briefs


def create_job_item(user_id: str, title: str, company: str = "", location: str = "", link: str = "", status: str = "identified") -> dict:
    data = load_runtime()
    job = {
        "id": str(uuid.uuid4()),
        "user_id": user_id,
        "title": title,
        "company": company,
        "location": location,
        "link": link,
        "status": status,
        "created_at": datetime.utcnow().isoformat()
    }
    data["jobs"].append(job)
    save_runtime(data)
    log_event(user_id, "job_saved", f"{title} | {company}")
    return job


def list_jobs(user_id: str, status: str | None = None) -> list:
    data = load_runtime()
    jobs = [j for j in data["jobs"] if j["user_id"] == user_id]
    if status:
        jobs = [j for j in jobs if j["status"] == status]
    return jobs


def update_job_status(user_id: str, job_id: str, status: str) -> dict | None:
    data = load_runtime()
    for job in data["jobs"]:
        if job["id"] == job_id and job["user_id"] == user_id:
            job["status"] = status
            job["updated_at"] = datetime.utcnow().isoformat()
            save_runtime(data)
            log_event(user_id, "job_status_updated", f"{job['title']} -> {status}")
            return job
    return None


def make_structured_brief(brief_type: str, subject: str, raw_text: str) -> str:
    return (
        f"{brief_type.upper()} BRIEF\n\n"
        f"Subject: {subject}\n\n"
        f"What it is:\n{raw_text}\n\n"
        f"Why it matters:\nRelevant to current priorities and decision making.\n\n"
        f"Top insights:\n"
        f"1. Identify the most important signal.\n"
        f"2. Focus on what is actionable.\n"
        f"3. Reduce noise and clutter.\n\n"
        f"Opportunities:\n- Clarify next move\n"
        f"- Use this for follow-up\n\n"
        f"Risks:\n- Missing follow-up\n"
        f"- Incomplete context\n\n"
        f"Recommended next move:\nTake one clear action and log it."
    )


def build_daily_review(user_id: str) -> str:
    pending_tasks = list_tasks(user_id, status="pending")
    reminders = list_reminders(user_id)
    jobs = list_jobs(user_id)
    mems = get_memories(user_id, limit=5)

    lines = [
        "LEGACY DAILY REVIEW",
        "",
        f"Pending tasks: {len(pending_tasks)}",
        f"Active reminders: {len(reminders)}",
        f"Tracked jobs: {len(jobs)}",
        "",
        "Top priorities:",
        "1. Close one important task",
        "2. Protect financial discipline",
        "3. Follow up on one opportunity",
        "",
        "Recent memory:"
    ]

    if mems:
        for item in mems[:3]:
            lines.append(f"- {item}")
    else:
        lines.append("- No recent key memory found")

    if pending_tasks:
        lines.append("")
        lines.append("Pending tasks:")
        for task in pending_tasks[:5]:
            lines.append(f"- {task['title']}")

    if reminders:
        lines.append("")
        lines.append("Reminders:")
        for reminder in reminders[:5]:
            lines.append(f"- {reminder['text']}")

    return "\n".join(lines)


# =========================
# REQUEST MODELS
# =========================

class ChatRequest(BaseModel):
    user_id: str
    message: str
    save_to_memory: bool = False


class MemoryRequest(BaseModel):
    user_id: str
    message: str


class TransactionRequest(BaseModel):
    user_id: str
    account_type: str
    type: str
    category: str
    amount: float
    note: str = ""

    @field_validator("account_type")
    @classmethod
    def validate_account(cls, value: str) -> str:
        return validate_account_type(value)

    @field_validator("type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        return validate_tx_type(value)


class GoalRequest(BaseModel):
    user_id: str
    account_type: str
    name: str
    goal_type: str
    target_amount: float
    current_amount: float = 0
    target_date: str | None = None

    @field_validator("account_type")
    @classmethod
    def validate_account(cls, value: str) -> str:
        return validate_account_type(value)


class GoalContributionRequest(BaseModel):
    user_id: str
    goal_id: int
    amount: float


class FinanceAnalysisRequest(BaseModel):
    user_id: str
    question: str


class BriefingRequest(BaseModel):
    user_id: str


class WhatsAppSendRequest(BaseModel):
    to: str
    message: str


class TaskRequest(BaseModel):
    user_id: str
    title: str
    due_date: str | None = None
    priority: str = "normal"


class ReminderRequest(BaseModel):
    user_id: str
    text: str
    when: str | None = None


class BriefRequest(BaseModel):
    user_id: str
    brief_type: str
    subject: str
    raw_text: str


class JobRequest(BaseModel):
    user_id: str
    title: str
    company: str = ""
    location: str = ""
    link: str = ""
    status: str = "identified"


class JobStatusRequest(BaseModel):
    user_id: str
    job_id: str
    status: str


# =========================
# CORE ROUTES
# =========================

@app.get("/")
def home():
    return {"message": "LEGACY is online"}


@app.get("/checkin/morning")
def morning_checkin():
    return {
        "type": "morning",
        "questions": [
            "What are your top 3 priorities today?",
            "Any expected income today?",
            "What spending do you expect today?",
            "Who needs follow-up today?",
            "What grows Veltric today?",
            "What grows your career today?",
        ],
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/checkin/midday")
def midday_checkin():
    return {
        "type": "midday",
        "questions": [
            "What have you completed so far?",
            "Any income or expense to log?",
            "Anything at risk of not being completed?",
            "Any opportunity worth capturing?",
        ],
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/checkin/evening")
def evening_checkin():
    return {
        "type": "evening",
        "questions": [
            "What did you complete today?",
            "What did you spend today?",
            "What did you earn today?",
            "What is still pending?",
            "What moves to tomorrow?",
        ],
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/feedback")
def feedback(user_id: str):
    feedback_items = []
    total_spent = 0.0
    total_income = 0.0
    savings_total = 0.0
    transaction_count = 0
    goals_count = 0
    memories_count = 0
    pending_tasks = len(list_tasks(user_id, status="pending"))
    active_reminders = len(list_reminders(user_id))
    tracked_jobs = len(list_jobs(user_id))

    try:
        transactions = get_transactions(user_id)
        if transactions is None:
            transactions = []

        transaction_count = len(transactions)

        for tx in transactions:
            tx_type = str(tx.get("type", "")).lower().strip()
            amount = float(tx.get("amount", 0) or 0)

            if tx_type == "expense":
                total_spent += amount
            elif tx_type == "income":
                total_income += amount
            elif tx_type == "saving":
                savings_total += amount
    except Exception as e:
        feedback_items.append(f"Could not fully read transactions: {str(e)}")

    try:
        goals = get_goals(user_id)
        if goals is None:
            goals = []
        goals_count = len(goals)
    except Exception as e:
        feedback_items.append(f"Could not fully read goals: {str(e)}")

    try:
        memories = get_memories(user_id, limit=20)
        if memories is None:
            memories = []
        memories_count = len(memories)
    except Exception as e:
        feedback_items.append(f"Could not fully read memory: {str(e)}")

    net_position = total_income - total_spent

    if transaction_count == 0:
        feedback_items.append("No financial activity logged yet — start by logging income, expenses, or savings.")
    else:
        feedback_items.append(f"You have logged {transaction_count} financial entries so far.")

    if total_spent > total_income and total_income > 0:
        feedback_items.append("Expenses are higher than income — tighten spending discipline.")
    elif total_income > total_spent:
        feedback_items.append("Income is ahead of expenses — maintain control and keep building.")
    elif total_income == 0 and total_spent > 0:
        feedback_items.append("You are spending without logged income — record income sources for accurate tracking.")

    if savings_total > 0:
        feedback_items.append("Savings contributions are being made — keep that momentum.")
    else:
        feedback_items.append("No savings logged yet — even small consistent saving builds momentum.")

    if goals_count == 0:
        feedback_items.append("No savings goals created yet — create goals for car, property, business assets, or emergency fund.")
    else:
        feedback_items.append(f"You currently have {goals_count} active goal(s) in the system.")

    if memories_count > 0:
        feedback_items.append("LEGACY memory is active and retaining context.")
    else:
        feedback_items.append("Memory is still light — save key goals, commitments, and opportunities.")

    if pending_tasks > 0:
        feedback_items.append(f"You have {pending_tasks} pending task(s) requiring attention.")
    if active_reminders > 0:
        feedback_items.append(f"You have {active_reminders} active reminder(s).")
    if tracked_jobs > 0:
        feedback_items.append(f"You are tracking {tracked_jobs} job opportunity/opportunities.")

    return {
        "user_id": user_id,
        "summary": {
            "total_income": total_income,
            "total_spent": total_spent,
            "total_saved": savings_total,
            "net_position": net_position,
            "transactions_logged": transaction_count,
            "goals_count": goals_count,
            "memory_items_seen": memories_count,
            "pending_tasks": pending_tasks,
            "active_reminders": active_reminders,
            "tracked_jobs": tracked_jobs,
        },
        "feedback": feedback_items,
        "timestamp": datetime.utcnow().isoformat(),
    }


# =========================
# MEMORY / CHAT / MONEY
# =========================

@app.post("/memory/add")
def memory_add(request: MemoryRequest):
    save_memory(request.user_id, request.message)
    log_event(request.user_id, "memory_saved", request.message)
    return {
        "message": "Memory saved successfully",
        "user_id": request.user_id,
        "saved": request.message,
    }


@app.get("/memory/{user_id}")
def memory_list(user_id: str, limit: int = Query(default=20)):
    memories = get_memories(user_id, limit=limit)
    return {"memories": memories}


@app.post("/chat")
def chat(request: ChatRequest):
    memories = get_memories(request.user_id, limit=5)
    reply = ask_legacy(request.message, memories=memories)

    if request.save_to_memory:
        save_memory(request.user_id, request.message)
        log_event(request.user_id, "memory_saved_from_chat", request.message)

    log_event(request.user_id, "chat", request.message)

    return {
        "response": reply,
        "memory_used": memories,
    }


@app.post("/budget/add")
def budget_add(request: TransactionRequest):
    add_transaction(
        user_id=request.user_id,
        account_type=request.account_type,
        tx_type=request.type,
        category=request.category,
        amount=request.amount,
        note=request.note,
    )
    log_event(request.user_id, "budget_added", f"{request.type} {request.amount} {request.category}")
    return {"message": "Transaction added successfully"}


@app.get("/budget/summary/{user_id}")
def budget_summary(user_id: str, account_type: str | None = Query(default=None)):
    if account_type is not None:
        account_type = validate_account_type(account_type)
    return get_budget_summary(user_id, account_type)


@app.get("/budget/transactions/{user_id}")
def budget_transactions(user_id: str, account_type: str | None = Query(default=None)):
    if account_type is not None:
        account_type = validate_account_type(account_type)
    return {"transactions": get_transactions(user_id, account_type=account_type)}


@app.get("/budget/overview/{user_id}")
def budget_overview(user_id: str):
    return get_full_financial_overview(user_id)


# =========================
# GOALS / PLANNER / BRIEFING
# =========================

@app.post("/goals/create")
def goals_create(request: GoalRequest):
    create_goal(
        user_id=request.user_id,
        account_type=request.account_type,
        name=request.name,
        goal_type=request.goal_type,
        target_amount=request.target_amount,
        current_amount=request.current_amount,
        target_date=request.target_date,
    )
    log_event(request.user_id, "goal_created", request.name)
    return {"message": "Savings goal created successfully"}


@app.post("/goals/add")
def goals_add(request: GoalContributionRequest):
    add_to_goal(
        user_id=request.user_id,
        goal_id=request.goal_id,
        amount=request.amount,
    )
    log_event(request.user_id, "goal_contribution", f"{request.goal_id} +{request.amount}")
    return {"message": "Amount added to goal successfully"}


@app.get("/goals/{user_id}")
def goals_list(user_id: str, account_type: str | None = Query(default=None)):
    if account_type is not None:
        account_type = validate_account_type(account_type)
    return {"goals": get_goals(user_id, account_type=account_type)}


@app.get("/planner/{user_id}")
def planner(user_id: str):
    return build_savings_plan(user_id)


@app.post("/finance/analyze")
def finance_analyze(request: FinanceAnalysisRequest):
    overview = get_full_financial_overview(request.user_id)
    goals = get_goals(request.user_id)
    plan = build_savings_plan(request.user_id)
    memories = get_memories(request.user_id, limit=10)

    finance_context = f"""
Financial overview:
{overview}

Savings goals:
{goals}

Savings plan:
{plan}

User question:
{request.question}
"""

    reply = ask_legacy(finance_context, memories=memories)
    log_event(request.user_id, "finance_analysis", request.question)

    return {
        "analysis": reply,
        "overview": overview,
        "goals": goals,
        "plan": plan,
    }


@app.post("/briefing")
def briefing(request: BriefingRequest):
    briefing_text = generate_briefing(request.user_id)
    log_event(request.user_id, "briefing_generated", "standard briefing")
    return {"briefing": briefing_text}


@app.get("/daily-review/{user_id}")
def daily_review(user_id: str):
    review = build_daily_review(user_id)
    log_event(user_id, "daily_review_generated", "daily review")
    return {"daily_review": review}


# =========================
# TASKS / REMINDERS / BRIEFS
# =========================

@app.post("/tasks/create")
def tasks_create(request: TaskRequest):
    task = create_task_item(request.user_id, request.title, request.due_date, request.priority)
    return {"message": "Task created successfully", "task": task}


@app.get("/tasks/{user_id}")
def tasks_list(user_id: str, status: str | None = Query(default=None)):
    return {"tasks": list_tasks(user_id, status=status)}


@app.post("/tasks/complete")
def tasks_complete(user_id: str, task_id: str):
    task = complete_task_item(user_id, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"message": "Task completed", "task": task}


@app.post("/reminders/create")
def reminders_create(request: ReminderRequest):
    reminder = create_reminder_item(request.user_id, request.text, request.when)
    return {"message": "Reminder created successfully", "reminder": reminder}


@app.get("/reminders/{user_id}")
def reminders_get(user_id: str):
    return {"reminders": list_reminders(user_id)}


@app.post("/briefs/create")
def briefs_create(request: BriefRequest):
    content = make_structured_brief(request.brief_type, request.subject, request.raw_text)
    brief = create_brief_item(request.user_id, request.brief_type, request.subject, content)
    return {"message": "Brief created successfully", "brief": brief}


@app.get("/briefs/{user_id}")
def briefs_get(user_id: str, brief_type: str | None = Query(default=None)):
    return {"briefs": list_briefs(user_id, brief_type=brief_type)}


# =========================
# JOBS MODULE
# =========================

@app.post("/jobs/create")
def jobs_create(request: JobRequest):
    job = create_job_item(
        request.user_id,
        request.title,
        request.company,
        request.location,
        request.link,
        request.status,
    )
    return {"message": "Job saved successfully", "job": job}


@app.get("/jobs/{user_id}")
def jobs_get(user_id: str, status: str | None = Query(default=None)):
    return {"jobs": list_jobs(user_id, status=status)}


@app.post("/jobs/status")
def jobs_status(request: JobStatusRequest):
    job = update_job_status(request.user_id, request.job_id, request.status)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"message": "Job status updated", "job": job}


@app.get("/jobs/briefing/{user_id}")
def jobs_briefing(user_id: str):
    jobs = list_jobs(user_id)
    lines = ["LEGACY JOB BRIEFING", ""]
    if not jobs:
        lines.append("No tracked jobs yet.")
    else:
        lines.append(f"Tracked jobs: {len(jobs)}")
        lines.append("")
        for job in jobs[:10]:
            lines.append(f"- {job['title']} | {job['company']} | {job['location']} | {job['status']}")
    return {"jobs_briefing": "\n".join(lines)}


@app.get("/jobs/search/{user_id}")
def jobs_search_placeholder(user_id: str, query: str):
    message = (
        f"Jobs search placeholder for '{query}'. "
        f"Use this route later to connect live search sources. "
        f"For now, save jobs manually with /jobs/create or through WhatsApp."
    )
    log_event(user_id, "job_search_requested", query)
    return {"message": message}


# =========================
# LOGS
# =========================

@app.get("/logs/{user_id}")
def logs_get(user_id: str):
    data = load_runtime()
    logs = [l for l in data["logs"] if l["user_id"] == user_id]
    return {"logs": logs}


# =========================
# WHATSAPP
# =========================

@app.post("/whatsapp/send")
def whatsapp_send(request: WhatsAppSendRequest):
    try:
        result = send_whatsapp_text(request.to, request.message)
        return {"status": "sent", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/whatsapp/webhook")
def verify_whatsapp_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == WHATSAPP_VERIFY_TOKEN:
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


@app.post("/whatsapp/webhook")
async def receive_whatsapp_webhook(request: Request):
    body = await request.json()

    try:
        entries = body.get("entry", [])
        for entry in entries:
            changes = entry.get("changes", [])
            for change in changes:
                value = change.get("value", {})
                messages = value.get("messages", [])

                for message in messages:
                    from_number = message.get("from")
                    msg_type = message.get("type")

                    if msg_type != "text":
                        continue

                    text_body = message.get("text", {}).get("body", "").strip()
                    if not text_body:
                        continue

                    user_id = from_number
                    text_lower = text_body.lower()

                    if text_lower.startswith("remember"):
                        content = text_body[len("remember"):].strip()
                        save_memory(user_id, content)
                        log_event(user_id, "memory_saved_whatsapp", content)
                        send_whatsapp_text(from_number, f"Noted. I will remember: {content}")
                        continue

                    if text_lower.startswith("spent"):
                        parts = text_body.split()
                        if len(parts) >= 3:
                            try:
                                amount = float(parts[1])
                            except ValueError:
                                send_whatsapp_text(from_number, "Format: spent 20 transport")
                                continue

                            category = parts[2]
                            add_transaction(
                                user_id=user_id,
                                account_type="personal",
                                tx_type="expense",
                                category=category,
                                amount=amount,
                                note=text_body,
                            )
                            log_event(user_id, "expense_logged_whatsapp", text_body)
                            send_whatsapp_text(from_number, f"Expense logged: {amount} on {category}")
                        else:
                            send_whatsapp_text(from_number, "Format: spent 20 transport")
                        continue

                    if text_lower.startswith("income"):
                        parts = text_body.split()
                        if len(parts) >= 3:
                            try:
                                amount = float(parts[1])
                            except ValueError:
                                send_whatsapp_text(from_number, "Format: income 150 consulting")
                                continue

                            category = parts[2]
                            add_transaction(
                                user_id=user_id,
                                account_type="personal",
                                tx_type="income",
                                category=category,
                                amount=amount,
                                note=text_body,
                            )
                            log_event(user_id, "income_logged_whatsapp", text_body)
                            send_whatsapp_text(from_number, f"Income logged: {amount} from {category}")
                        else:
                            send_whatsapp_text(from_number, "Format: income 150 consulting")
                        continue

                    if text_lower.startswith("save"):
                        parts = text_body.split()
                        if len(parts) >= 3:
                            try:
                                amount = float(parts[1])
                            except ValueError:
                                send_whatsapp_text(from_number, "Format: save 50 vehicle")
                                continue

                            category = parts[2]
                            add_transaction(
                                user_id=user_id,
                                account_type="personal",
                                tx_type="saving",
                                category=category,
                                amount=amount,
                                note=text_body,
                            )
                            log_event(user_id, "saving_logged_whatsapp", text_body)
                            send_whatsapp_text(from_number, f"Savings logged: {amount} towards {category}")
                        else:
                            send_whatsapp_text(from_number, "Format: save 50 vehicle")
                        continue

                    if text_lower.startswith("task "):
                        title = text_body[5:].strip()
                        if not title:
                            send_whatsapp_text(from_number, "Format: task follow up AGS")
                            continue
                        task = create_task_item(user_id, title)
                        send_whatsapp_text(from_number, f"Task created: {task['title']}")
                        continue

                    if text_lower.startswith("remind "):
                        reminder_text = text_body[7:].strip()
                        if not reminder_text:
                            send_whatsapp_text(from_number, "Format: remind call AGS tomorrow")
                            continue
                        reminder = create_reminder_item(user_id, reminder_text)
                        send_whatsapp_text(from_number, f"Reminder created: {reminder['text']}")
                        continue

                    if text_lower.startswith("brief person "):
                        subject = text_body[13:].strip()
                        content = make_structured_brief("person", subject, subject)
                        create_brief_item(user_id, "person", subject, content)
                        send_whatsapp_text(from_number, content)
                        continue

                    if text_lower.startswith("brief company "):
                        subject = text_body[14:].strip()
                        content = make_structured_brief("company", subject, subject)
                        create_brief_item(user_id, "company", subject, content)
                        send_whatsapp_text(from_number, content)
                        continue

                    if text_lower.startswith("brief opportunity "):
                        subject = text_body[18:].strip()
                        content = make_structured_brief("opportunity", subject, subject)
                        create_brief_item(user_id, "opportunity", subject, content)
                        send_whatsapp_text(from_number, content)
                        continue

                    if text_lower.startswith("brief decision "):
                        subject = text_body[15:].strip()
                        content = make_structured_brief("decision", subject, subject)
                        create_brief_item(user_id, "decision", subject, content)
                        send_whatsapp_text(from_number, content)
                        continue

                    if text_lower == "daily review":
                        review = build_daily_review(user_id)
                        send_whatsapp_text(from_number, review)
                        continue

                    if text_lower == "feedback":
                        fb = feedback(user_id)
                        summary = fb["summary"]
                        lines = [
                            "LEGACY FEEDBACK",
                            "",
                            f"Income: {summary['total_income']}",
                            f"Spent: {summary['total_spent']}",
                            f"Saved: {summary['total_saved']}",
                            f"Net: {summary['net_position']}",
                            f"Transactions: {summary['transactions_logged']}",
                            f"Pending tasks: {summary['pending_tasks']}",
                            f"Reminders: {summary['active_reminders']}",
                            f"Jobs tracked: {summary['tracked_jobs']}",
                            "",
                        ]
                        lines.extend(f"- {item}" for item in fb["feedback"])
                        send_whatsapp_text(from_number, "\n".join(lines))
                        continue

                    if text_lower == "briefing":
                        briefing_text = generate_briefing(user_id)
                        send_whatsapp_text(from_number, briefing_text)
                        continue

                    if text_lower.startswith("job add "):
                        payload = text_body[8:].strip()
                        title = payload
                        job = create_job_item(user_id, title=title)
                        send_whatsapp_text(from_number, f"Job saved: {job['title']}")
                        continue

                    if text_lower == "jobs":
                        jobs = list_jobs(user_id)
                        if not jobs:
                            send_whatsapp_text(from_number, "No tracked jobs yet.")
                        else:
                            lines = ["Tracked jobs:"]
                            for job in jobs[:10]:
                                lines.append(f"- {job['title']} | {job['company']} | {job['status']}")
                            send_whatsapp_text(from_number, "\n".join(lines))
                        continue

                    if text_lower == "job briefing":
                        jb = jobs_briefing(user_id)
                        send_whatsapp_text(from_number, jb["jobs_briefing"])
                        continue

                    save_memory(user_id, text_body)
                    log_event(user_id, "whatsapp_chat", text_body)

                    memories = get_memories(user_id, limit=5)
                    reply = ask_legacy(text_body, memories=memories)
                    send_whatsapp_text(from_number, reply)

        return {"status": "ok"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))