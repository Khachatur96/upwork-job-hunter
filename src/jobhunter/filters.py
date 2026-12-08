"""Hard filters: cheap, deterministic rules that run BEFORE any LLM call."""

import re
from datetime import datetime, timezone

from jobhunter.config import Settings
from jobhunter.schemas import JobPosting, JobType


def rejection_reason(job: JobPosting, s: Settings, now: datetime | None = None) -> str | None:
    """Return why the job should be dropped, or None if it passes."""
    now = now or datetime.now(timezone.utc)

    age_hours = (now - job.published_at).total_seconds() / 3600
    if age_hours > s.max_job_age_hours:
        return f"too old ({age_hours:.0f}h)"

    if job.total_hired > 0 or job.total_offered > 0:
        return "already hired/offered"

    if job.proposals_max is not None and job.proposals_max > s.max_proposals:
        return f"too many proposals (up to {job.proposals_max})"

    if not job.client.payment_verified:
        return "payment not verified"

    if job.client.total_hires < s.min_client_hires:
        return "client has no hires (rarely leaves reviews)"

    if job.client.rating is not None and job.client.rating < s.min_client_rating:
        return f"client rating {job.client.rating} below {s.min_client_rating}"

    if job.job_type == JobType.fixed:
        if job.budget is not None and job.budget < s.min_fixed_budget:
            return f"budget ${job.budget:.0f} too low"
    elif job.hourly_max is not None and job.hourly_max < s.min_hourly_rate:
        return f"hourly max ${job.hourly_max:.0f} too low"

    text = f"{job.title} {job.description} {' '.join(job.skills)}".lower()
    for kw in s.blocked_keywords:
        # word boundaries so "ios" does not match "portfolios"
        if re.search(rf"\b{re.escape(kw)}\b", text):
            return f"blocked keyword: {kw!r}"

    return None
