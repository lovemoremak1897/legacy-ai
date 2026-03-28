import time
import webbrowser
from datetime import datetime
from urllib.parse import quote

import requests
import pyautogui

BASE_URL = "http://127.0.0.1:8000"
PHONE_NUMBER = "+263773494085"


def log(message: str):
    print(f"[{datetime.now().isoformat()}] {message}")


def open_whatsapp_and_send(message: str):
    try:
        encoded_message = quote(message)
        url = f"https://web.whatsapp.com/send?phone={PHONE_NUMBER}&text={encoded_message}"

        log("Opening WhatsApp Web...")
        webbrowser.open(url)

        time.sleep(20)

        log("Pressing Enter to send message...")
        pyautogui.press("enter")

        time.sleep(5)
        log("WhatsApp message sent.")
    except Exception as e:
        log(f"WhatsApp send error: {e}")


def format_checkin_message(data: dict) -> str:
    label = str(data.get("type", "check-in")).upper()
    questions = data.get("questions", [])
    lines = [f"LEGACY {label} CHECK-IN", ""]

    for i, question in enumerate(questions, start=1):
        lines.append(f"{i}. {question}")

    return "\n".join(lines)


def format_feedback_message(data: dict) -> str:
    summary = data.get("summary", {})
    feedback_items = data.get("feedback", [])

    lines = [
        "LEGACY FEEDBACK",
        "",
        f"Income: {summary.get('total_income', 0)}",
        f"Spent: {summary.get('total_spent', 0)}",
        f"Saved: {summary.get('total_saved', 0)}",
        f"Net: {summary.get('net_position', 0)}",
        f"Transactions: {summary.get('transactions_logged', 0)}",
        f"Goals: {summary.get('goals_count', 0)}",
        "",
        "Key feedback:"
    ]

    if feedback_items:
        for item in feedback_items:
            lines.append(f"- {item}")
    else:
        lines.append("- No feedback items available yet.")

    return "\n".join(lines)


def call_endpoint(path: str):
    try:
        response = requests.get(f"{BASE_URL}{path}", timeout=20)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        log(f"API error on {path}: {e}")
        return None


def run_cycle(checkin_path: str):
    checkin_data = call_endpoint(checkin_path)
    if checkin_data:
        checkin_message = format_checkin_message(checkin_data)
        open_whatsapp_and_send(checkin_message)

    time.sleep(10)

    feedback_data = call_endpoint("/feedback?user_id=1")
    if feedback_data:
        feedback_message = format_feedback_message(feedback_data)
        open_whatsapp_and_send(feedback_message)


def main():
    log("LEGACY WhatsApp Bridge Online")

    last_morning = None
    last_midday = None
    last_evening = None

    while True:
        now = datetime.now()
        today = now.date()
        hour = now.hour

        if hour >= 7 and last_morning != today:
            run_cycle("/checkin/morning")
            last_morning = today

        if hour >= 12 and last_midday != today:
            run_cycle("/checkin/midday")
            last_midday = today

        if hour >= 18 and last_evening != today:
            run_cycle("/checkin/evening")
            last_evening = today

        time.sleep(60)


if __name__ == "__main__":
    main()