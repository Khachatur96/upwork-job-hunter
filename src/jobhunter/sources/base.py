from typing import Protocol

from jobhunter.schemas import JobPosting


class JobSource(Protocol):
    """Anything that can return recent job postings. Swap implementations via JOB_SOURCE."""

    def fetch_recent(self) -> list[JobPosting]: ...
