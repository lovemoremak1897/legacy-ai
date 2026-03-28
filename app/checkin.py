from datetime import datetime
from sqlalchemy.orm import Session
from models import Task, BudgetEntry, MemoryItem, SavingsGoal

def generate_morning_questions():
    return [
        "What are your top 3 priorities today?",
        "Any expected income today?",
        "What spending do you expect today?",
        "Who needs follow-up today?",
        "What grows Veltric today?",
        "What grows your career today?"
    ]

def generate_evening_questions():
    return [
        "What did you complete today?",
        "What did you spend today?",
        "What did you earn today?",
        "What is still pending?",
        "What moves to tomorrow?"
    ]


def generate_feedback(db: Session, user_id: int):
    tasks = db.query(Task).filter(Task.user_id == user_id, Task.status != "done").count()
    expenses = db.query(BudgetEntry).filter(BudgetEntry.user_id == user_id, BudgetEntry.entry_type == "expense").all()

    total_spent = sum([e.amount for e in expenses])

    feedback = []

    if tasks > 5:
        feedback.append("You have too many pending tasks — focus and close items.")

    if total_spent > 50:
        feedback.append("Spending is rising — control non-essential expenses.")

    if not feedback:
        feedback.append("Good control. Stay disciplined and execute.")

    return {
        "pending_tasks": tasks,
        "total_spent": total_spent,
        "feedback": feedback,
        "timestamp": datetime.utcnow()
    }