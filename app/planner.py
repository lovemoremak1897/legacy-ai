from datetime import date, datetime
from app.goals import get_goals
from app.budget import get_full_financial_overview


def months_until(target_date: str | None) -> int | None:
    if not target_date:
        return None

    today = date.today()
    target = datetime.strptime(target_date, "%Y-%m-%d").date()

    months = (target.year - today.year) * 12 + (target.month - today.month)
    if target.day > today.day:
        months += 1

    return max(months, 1)


def build_savings_plan(user_id: str) -> dict:
    goals = get_goals(user_id)
    overview = get_full_financial_overview(user_id)

    business_available = overview["business"]["available_balance"]
    personal_available = overview["personal"]["available_balance"]

    plans = []

    for goal in goals:
        remaining = max(goal["remaining_amount"], 0)
        months_left = months_until(goal["target_date"])

        if months_left:
            required_monthly = round(remaining / months_left, 2)
        else:
            required_monthly = None

        available_pool = business_available if goal["account_type"] == "business" else personal_available

        if required_monthly is None:
            affordability = "No target date set"
        elif available_pool <= 0:
            affordability = "Not affordable with current free cash flow"
        elif required_monthly <= available_pool:
            affordability = "Affordable"
        else:
            affordability = "Needs adjustment"

        plans.append({
            "goal_id": goal["id"],
            "name": goal["name"],
            "account_type": goal["account_type"],
            "target_amount": goal["target_amount"],
            "current_amount": goal["current_amount"],
            "remaining_amount": remaining,
            "target_date": goal["target_date"],
            "months_left": months_left,
            "required_monthly_saving": required_monthly,
            "available_pool": available_pool,
            "affordability": affordability,
        })

    return {
        "overview": overview,
        "plans": plans
    }