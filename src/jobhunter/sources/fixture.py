import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jobhunter.schemas import JobPosting


class FixtureSource:
    """Reads jobs from a local JSON file. Use for development and tests.

    An item may give "published_hours_ago" instead of "published_at", so sample jobs
    always look fresh no matter when you run it.
    """

    def __init__(self, path: Path):
        self.path = Path(path)

    def fetch_recent(self) -> list[JobPosting]:
        now = datetime.now(timezone.utc)
        jobs = []
        for item in json.loads(self.path.read_text()):
            hours = item.pop("published_hours_ago", None)
            if hours is not None:
                item["published_at"] = (now - timedelta(hours=hours)).isoformat()
            jobs.append(JobPosting.model_validate(item))
        return jobs
