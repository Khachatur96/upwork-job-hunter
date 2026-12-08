from typing import Protocol

import httpx

from jobhunter.db import JobRecord


class Notifier(Protocol):
    def send(self, jobs: list[JobRecord]) -> None: ...


def format_alert(jobs: list[JobRecord]) -> str:
    lines = [f"Upwork: {len(jobs)} new match{'es' if len(jobs) != 1 else ''}"]
    for job in jobs:
        d = job.score_details or {}
        lines.append(f"\n[{job.score}/10] {job.title}\n{d.get('reason', '')}\n{job.url}")
    return "\n".join(lines)


class ConsoleNotifier:
    def send(self, jobs: list[JobRecord]) -> None:
        print(format_alert(jobs))


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str):
        self.url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        self.chat_id = chat_id

    def send(self, jobs: list[JobRecord]) -> None:
        resp = httpx.post(
            self.url,
            json={"chat_id": self.chat_id, "text": format_alert(jobs), "disable_web_page_preview": True},
            timeout=15,
        )
        resp.raise_for_status()
