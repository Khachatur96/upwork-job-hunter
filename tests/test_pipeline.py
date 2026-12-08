from sqlalchemy import select

from conftest import FakeJudge, RecordingNotifier
from jobhunter.db import JobRecord
from jobhunter.pipeline import run_scan
from jobhunter.sources import FixtureSource


def _statuses(session_factory) -> dict[str, str]:
    with session_factory() as s:
        return {r.id: r.status for r in s.scalars(select(JobRecord))}


def test_full_scan_on_sample_jobs(settings, session_factory, store):
    judge, notifier = FakeJudge(), RecordingNotifier()
    result = run_scan(FixtureSource(settings.fixture_path), session_factory, settings, store, judge, notifier)

    assert result.fetched == 5 and result.new == 5
    statuses = _statuses(session_factory)
    # WordPress (blocked keyword) and the $20 / 50-proposal job never reach the LLM
    assert statuses["sample-003"] == "filtered_out"
    assert statuses["sample-004"] == "filtered_out"
    assert "sample-003" not in judge.scored and "sample-004" not in judge.scored
    # The three good-fit jobs are drafted and sent in ONE notification
    assert {statuses[i] for i in ("sample-001", "sample-002", "sample-005")} == {"notified"}
    assert len(notifier.calls) == 1 and sorted(notifier.calls[0]) == ["sample-001", "sample-002", "sample-005"]
    # The scorer received RAG excerpts from the profile
    assert judge.experience_seen["sample-002"]


def test_second_scan_skips_seen_jobs(settings, session_factory, store):
    source = FixtureSource(settings.fixture_path)
    run_scan(source, session_factory, settings, store, FakeJudge(), RecordingNotifier())

    judge, notifier = FakeJudge(), RecordingNotifier()
    result = run_scan(source, session_factory, settings, store, judge, notifier)
    assert result.new == 0
    assert judge.scored == [] and notifier.calls == []


def test_llm_failure_is_retried_next_scan(settings, session_factory, store):
    source = FixtureSource(settings.fixture_path)
    result = run_scan(source, session_factory, settings, store,
                      FakeJudge(fail_ids={"sample-001"}), RecordingNotifier())
    assert len(result.errors) == 1
    assert "sample-001" not in _statuses(session_factory)

    judge = FakeJudge()
    result = run_scan(source, session_factory, settings, store, judge, RecordingNotifier())
    assert result.new == 1 and judge.scored == ["sample-001"]
