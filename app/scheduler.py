import threading
import time
from datetime import datetime


class LegacyScheduler:
    def __init__(self, load_runtime, save_runtime, send_whatsapp_text, log_event):
        self.load_runtime = load_runtime
        self.save_runtime = save_runtime
        self.send_whatsapp_text = send_whatsapp_text
        self.log_event = log_event
        self._started = False

    def _mode_for_hour(self, hour: int) -> str | None:
        if hour == 6:
            return "morning"
        if hour == 12:
            return "midday"
        if hour == 19:
            return "evening"
        return None

    def _already_sent_today(self, runtime_data: dict, user_id: str, mode: str, date_str: str) -> bool:
        for item in runtime_data.get("proactive_runs", []):
            if (
                item.get("user_id") == user_id
                and item.get("mode") == mode
                and item.get("date") == date_str
            ):
                return True
        return False

    def _mark_sent_today(self, runtime_data: dict, user_id: str, mode: str, date_str: str):
        runtime_data.setdefault("proactive_runs", []).append(
            {
                "user_id": user_id,
                "mode": mode,
                "date": date_str,
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        self.save_runtime(runtime_data)

    def _enabled_users(self, runtime_data: dict) -> list:
        return [
            u
            for u in runtime_data.get("proactive_users", [])
            if u.get("enabled", False) is True
        ]

    def _run_loop(self):
        while True:
            try:
                now = datetime.now()
                mode = self._mode_for_hour(now.hour)

                if mode:
                    date_str = now.strftime("%Y-%m-%d")
                    runtime_data = self.load_runtime()
                    users = self._enabled_users(runtime_data)

                    if users:
                        from app.proactive import get_proactive_messages

                        for user in users:
                            user_id = user.get("user_id")
                            number = user.get("number") or user.get("whatsapp_number")

                            if not user_id or not number:
                                continue

                            if self._already_sent_today(runtime_data, user_id, mode, date_str):
                                continue

                            messages = get_proactive_messages(user_id, runtime_data, mode)
                            for message in messages:
                                self.send_whatsapp_text(number, message)

                            self.log_event(user_id, "proactive_sent", mode)

                            runtime_data = self.load_runtime()
                            self._mark_sent_today(runtime_data, user_id, mode, date_str)

                time.sleep(60)
            except Exception as e:
                print("SCHEDULER ERROR:", repr(e))
                time.sleep(60)

    def start(self):
        if self._started:
            return

        self._started = True
        thread = threading.Thread(target=self._run_loop, daemon=True)
        thread.start()