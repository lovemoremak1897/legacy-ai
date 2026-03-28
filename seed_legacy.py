import requests

BASE_URL = "http://127.0.0.1:8000"
USER_ID = "1"


def add_memory(message: str):
    payload = {
        "user_id": USER_ID,
        "message": message
    }
    response = requests.post(f"{BASE_URL}/memory/add", json=payload, timeout=20)
    response.raise_for_status()
    return response.json()


def add_transaction(account_type: str, tx_type: str, category: str, amount: float, note: str):
    payload = {
        "user_id": USER_ID,
        "account_type": account_type,
        "type": tx_type,
        "category": category,
        "amount": amount,
        "note": note
    }
    response = requests.post(f"{BASE_URL}/budget/add", json=payload, timeout=20)
    response.raise_for_status()
    return response.json()


def create_goal(account_type: str, name: str, goal_type: str, target_amount: float, current_amount: float = 0):
    payload = {
        "user_id": USER_ID,
        "account_type": account_type,
        "name": name,
        "goal_type": goal_type,
        "target_amount": target_amount,
        "current_amount": current_amount,
        "target_date": None
    }
    response = requests.post(f"{BASE_URL}/goals/create", json=payload, timeout=20)
    response.raise_for_status()
    return response.json()


def main():
    print("Seeding LEGACY with real operating context...")

    memories = [
        "My top focus is building LEGACY into a daily operating system.",
        "Veltric Solutions growth is a key business priority.",
        "I want LEGACY to help me manage spending, saving, and business growth.",
        "I want to save for a company vehicle, property, and business assets.",
        "LEGACY must remind me daily about priorities, follow-ups, and finances."
    ]

    for item in memories:
        result = add_memory(item)
        print("Memory added:", result)

    transactions = [
        ("personal", "income", "starting_balance", 500.0, "Initial personal operating balance"),
        ("personal", "saving", "emergency_fund", 50.0, "Initial savings contribution"),
        ("business", "income", "capital", 300.0, "Initial business working capital"),
        ("business", "expense", "operations", 40.0, "Initial business operating expense")
    ]

    for account_type, tx_type, category, amount, note in transactions:
        result = add_transaction(account_type, tx_type, category, amount, note)
        print("Transaction added:", result)

    goals = [
        ("business", "Company Vehicle", "asset", 12000.0, 0.0),
        ("personal", "Property Fund", "property", 25000.0, 0.0),
        ("business", "Business Asset Growth", "equipment", 8000.0, 0.0)
    ]

    for account_type, name, goal_type, target_amount, current_amount in goals:
        result = create_goal(account_type, name, goal_type, target_amount, current_amount)
        print("Goal created:", result)

    print("LEGACY seed complete.")


if __name__ == "__main__":
    main()