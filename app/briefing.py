from app.ai import ask_legacy
from app.memory import get_memories
from app.budget import get_full_financial_overview
from app.goals import get_goals
from app.planner import build_savings_plan


def generate_briefing(user_id: str) -> str:
    memories = get_memories(user_id, limit=10)
    overview = get_full_financial_overview(user_id)
    goals = get_goals(user_id)
    plan = build_savings_plan(user_id)

    prompt = f"""
Generate a concise executive briefing for this user.

Include:
- strategic focus
- money position
- savings goal progress
- key risks
- best opportunities
- practical next moves

Financial overview:
{overview}

Goals:
{goals}

Savings plan:
{plan}
"""

    return ask_legacy(prompt, memories=memories)