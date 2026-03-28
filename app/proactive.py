from datetime import datetime
from app.memory import get_memories

try:
    from app.budget import get_transactions
except Exception:
    def get_transactions(user_id, account_type=None):
        return []

try:
    from app.goals import get_goals
except Exception:
    def get_goals(user_id, account_type=None):
        return []


def _safe_memories(user_id: str, limit: int = 5):
    try:
        return get_memories(user_id, limit=limit) or []
    except Exception:
        return []


def _safe_transactions(user_id: str):
    try:
        tx = get_transactions(user_id)
        return tx or []
    except Exception:
        return []


def _safe_goals(user_id: str):
    try:
        goals = get_goals(user_id)
        return goals or []
    except Exception:
        return []


def _pending_tasks(runtime_data: dict, user_id: str) -> int:
    return len(
        [
            t
            for t in runtime_data.get("tasks", [])
            if t.get("user_id") == user_id and t.get("status", "pending") == "pending"
        ]
    )


def _active_reminders(runtime_data: dict, user_id: str) -> int:
    return len(
        [
            r
            for r in runtime_data.get("reminders", [])
            if r.get("user_id") == user_id and r.get("status", "active") == "active"
        ]
    )


def _tracked_jobs(runtime_data: dict, user_id: str) -> list:
    return [j for j in runtime_data.get("jobs", []) if j.get("user_id") == user_id]


def _totals(user_id: str):
    income = 0.0
    expense = 0.0
    saving = 0.0

    for item in _safe_transactions(user_id):
        tx_type = str(item.get("type", "")).lower().strip()
        amount = float(item.get("amount", 0) or 0)

        if tx_type == "income":
            income += amount
        elif tx_type == "expense":
            expense += amount
        elif tx_type == "saving":
            saving += amount

    return income, expense, saving


def build_morning_brief(user_id: str, runtime_data: dict) -> str:
    pending = _pending_tasks(runtime_data, user_id)
    reminders = _active_reminders(runtime_data, user_id)
    jobs = _tracked_jobs(runtime_data, user_id)
    memories = _safe_memories(user_id, limit=5)

    lines = [
        "LEGACY MORNING BRIEF",
        "",
        f"Date: {datetime.now().strftime('%Y-%m-%d')}",
        f"Pending tasks: {pending}",
        f"Active reminders: {reminders}",
        f"Tracked jobs: {len(jobs)}",
        "",
        "Focus for today:",
        "1. Complete one meaningful task",
        "2. Protect your spending discipline",
        "3. Push one business or career opportunity",
    ]

    if memories:
        lines.append("")
        lines.append("Recent memory:")
        for item in memories[:3]:
            lines.append(f"- {item}")

    return "\n".join(lines)


def build_midday_check(user_id: str, runtime_data: dict) -> str:
    pending = _pending_tasks(runtime_data, user_id)
    income, expense, saving = _totals(user_id)

    lines = [
        "LEGACY MIDDAY CHECK",
        "",
        f"Pending tasks: {pending}",
        f"Income logged: {income}",
        f"Expenses logged: {expense}",
        f"Savings logged: {saving}",
        "",
        "Midday questions:",
        "- What have you completed so far?",
        "- What still must be finished today?",
        "- Have you logged all spending and income so far?",
    ]
    return "\n".join(lines)


def build_evening_review(user_id: str, runtime_data: dict) -> str:
    pending = _pending_tasks(runtime_data, user_id)
    income, expense, saving = _totals(user_id)

    lines = [
        "LEGACY EVENING REVIEW",
        "",
        f"Income logged: {income}",
        f"Expenses logged: {expense}",
        f"Savings logged: {saving}",
        f"Pending tasks remaining: {pending}",
        "",
        "End-of-day review:",
        "- What did you complete today?",
        "- What remains unfinished?",
        "- What moves to tomorrow?",
    ]
    return "\n".join(lines)


def build_spending_alert(user_id: str) -> str | None:
    income, expense, _ = _totals(user_id)

    if income > 0 and expense > income:
        return (
            "LEGACY SPENDING ALERT\n\n"
            f"Expenses ({expense}) are above income ({income}).\n"
            "Recommended move: stop non-essential spending and protect cash flow."
        )

    return None


def build_savings_nudge(user_id: str) -> str | None:
    goals = _safe_goals(user_id)
    if not goals:
        return (
            "LEGACY SAVINGS NUDGE\n\n"
            "You have no savings goals yet. Create one for a car, property, business asset, or emergency fund."
        )

    slow_goals = []
    for g in goals:
        target = float(g.get("target_amount", 0) or 0)
        current = float(g.get("current_amount", 0) or 0)

        if target > 0 and (current / target) < 0.25:
            slow_goals.append((g.get("name", "Unnamed goal"), current, target))

    if not slow_goals:
        return None

    lines = ["LEGACY SAVINGS NUDGE", "", "Goals needing momentum:"]
    for name, current, target in slow_goals[:5]:
        lines.append(f"- {name}: {current} / {target}")

    lines.append("")
    lines.append("Suggested move: add even a small amount today to keep momentum.")
    return "\n".join(lines)


def build_job_nudge(user_id: str, runtime_data: dict) -> str | None:
    jobs = _tracked_jobs(runtime_data, user_id)
    open_jobs = [j for j in jobs if j.get("status", "identified") in {"identified", "pending"}]

    if not open_jobs:
        return None

    lines = ["LEGACY JOB NUDGE", "", "Opportunities needing follow-up:"]
    for job in open_jobs[:5]:
        title = job.get("title", "")
        company = job.get("company", "")
        status = job.get("status", "")
        lines.append(f"- {title} | {company} | {status}")

    lines.append("")
    lines.append("Recommended move: take action on at least one today.")
    return "\n".join(lines)


def get_proactive_messages(user_id: str, runtime_data: dict, mode: str) -> list[str]:
    messages: list[str] = []

    if mode == "morning":
        messages.append(build_morning_brief(user_id, runtime_data))
        savings_nudge = build_savings_nudge(user_id)
        if savings_nudge:
            messages.append(savings_nudge)

    elif mode == "midday":
        messages.append(build_midday_check(user_id, runtime_data))
        spending_alert = build_spending_alert(user_id)
        if spending_alert:
            messages.append(spending_alert)

    elif mode == "evening":
        messages.append(build_evening_review(user_id, runtime_data))
        job_nudge = build_job_nudge(user_id, runtime_data)
        if job_nudge:
            messages.append(job_nudge)

    return [m for m in messages if m and m.strip()]