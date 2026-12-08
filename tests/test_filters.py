from datetime import datetime, timedelta, timezone

import pytest

from conftest import make_job
from jobhunter.filters import rejection_reason
from jobhunter.schemas import Client, JobType


def test_good_job_passes(settings):
    assert rejection_reason(make_job(), settings) is None


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({"published_at": datetime.now(timezone.utc) - timedelta(hours=48)}, "too old"),
        ({"total_hired": 1}, "already hired"),
        ({"proposals_max": 50}, "too many proposals"),
        ({"budget": 20}, "budget $20 too low"),
        ({"job_type": JobType.hourly, "budget": None, "hourly_max": 10}, "hourly max"),
        ({"title": "WordPress site fix"}, "blocked keyword"),
        ({"client": Client(rating=4.9, total_hires=0, payment_verified=True)}, "no hires"),
        ({"client": Client(rating=3.9, total_hires=5, payment_verified=True)}, "rating 3.9"),
        ({"client": Client(rating=4.9, total_hires=5, payment_verified=False)}, "payment not verified"),
    ],
)
def test_rejections(settings, overrides, expected):
    reason = rejection_reason(make_job(**overrides), settings)
    assert reason is not None and expected in reason


def test_keyword_uses_word_boundaries(settings):
    # "ios" must not match "portfolios"
    job = make_job(description="Please share portfolios of FastAPI work")
    assert rejection_reason(job, settings) is None


def test_blocked_keywords_parsed_from_env_string(monkeypatch):
    from jobhunter.config import Settings

    monkeypatch.setenv("BLOCKED_KEYWORDS", "Java, Go ,")
    assert Settings(_env_file=None).blocked_keywords == ["java", "go"]
