import time
from datetime import datetime
import requests

BASE_URL = "http://127.0.0.1:8000"


def trigger_checkin(endpoint: str, label: str):
    url = f"{BASE_URL}{endpoint}"
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        data = response.json()

        print(f"\n[{datetime.now().isoformat()}] LEGACY {label} CHECK-IN")
        print(data)

        # ALSO GET FEEDBACK AFTER CHECK-IN
        feedback = requests.get(f"{BASE_URL}/feedback?user_id=1").json()
        print(f"\n[{datetime.now().isoformat()}] LEGACY FEEDBACK")
        print(feedback)

    except requests.exceptions.RequestException as e:
        print(f"\n[{datetime.now().isoformat()}] LEGACY ERROR")
        print(f"Request failed: {e}")
    except Exception as e:
        print(f"\n[{datetime.now().isoformat()}] LEGACY ERROR")
        print(f"Unexpected error: {e}")


def main():
    print("LEGACY scheduler online")

    last_morning = None
    last_midday = None
    last_evening = None

    while True:
        now = datetime.now()
        today = now.date()
        hour = now.hour

        if hour >= 7 and last_morning != today:
            trigger_checkin("/checkin/morning", "MORNING")
            last_morning = today

        if hour >= 12 and last_midday != today:
            trigger_checkin("/checkin/midday", "MIDDAY")
            last_midday = today

        if hour >= 18 and last_evening != today:
            trigger_checkin("/checkin/evening", "EVENING")
            last_evening = today

        time.sleep(60)


if __name__ == "__main__":
    main()