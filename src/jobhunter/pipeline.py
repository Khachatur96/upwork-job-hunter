"""One scan: fetch -> dedupe -> hard filter -> retrieve -> score -> draft -> save -> notify."""

import logging
from dataclasses import dataclass, field

from sqlalchemy.orm import Session, sessionmaker

from jobhunter.config import Settings
from jobhunter.db import JobRecord, JobStatus, known_ids
from jobhunter.filters import rejection_reason
from jobhunter.llm import JobJudge, LLMError
from jobhunter.notifier import Notifier
from jobhunter.profile_store import ProfileStore
from jobhunter.schemas import JobPosting
from jobhunter.sources.base import JobSource

log = logging.getLogger(__name__)


@dataclass
class ScanResult:
    fetched: int = 0
    new: int = 0
    filtered_out: int = 0
    scored: int = 0
    drafted: int = 0
    errors: list[str] = field(default_factory=list)


def process_job(
    job: JobPosting,
    session: Session,
    settings: Settings,
    store: ProfileStore,
    judge: JobJudge,
    result: ScanResult,
) -> JobRecord:
    record = JobRecord(id=job.id, title=job.title, url=job.url, posting=job.model_dump(mode="json"))
    session.add(record)

    reason = rejection_reason(job, settings)
    if reason:
        record.status = JobStatus.filtered_out.value
        record.filter_reason = reason
        result.filtered_out += 1
        return record

    experience = store.search(job.short_text())
    try:
        fit = judge.score(job, experience)
        record.score = fit.score
        record.score_details = fit.model_dump()
        record.status = JobStatus.scored.value
        result.scored += 1

        if fit.score >= settings.draft_min_score:
            draft = judge.draft(job, experience, fit)
            questions = "\n".join(f"- {q}" for q in draft.questions_for_client)
            record.proposal_draft = f"{draft.cover_letter}\n\nQuestions:\n{questions}"
            record.status = JobStatus.drafted.value
            result.drafted += 1
    except LLMError:
        # Don't save the job, so the next scan sees it as new and retries it.
        session.expunge(record)
        raise
    return record


def run_scan(
    source: JobSource,
    session_factory: sessionmaker[Session],
    settings: Settings,
    store: ProfileStore,
    judge: JobJudge,
    notifier: Notifier,
) -> ScanResult:
    result = ScanResult()
    jobs = source.fetch_recent()
    result.fetched = len(jobs)

    with session_factory() as session:
        seen = known_ids(session, [j.id for j in jobs])
        fresh = [j for j in jobs if j.id not in seen]
        result.new = len(fresh)

        to_notify: list[JobRecord] = []
        for job in fresh:
            try:
                record = process_job(job, session, settings, store, judge, result)
            except LLMError as e:
                log.warning("LLM failed for job %s: %s", job.id, e)
                result.errors.append(f"{job.id}: {e}")
                continue
            session.commit()  # commit per job so a crash mid-scan keeps earlier work
            if record.status == JobStatus.drafted.value:
                to_notify.append(record)

        if to_notify:
            to_notify.sort(key=lambda r: r.score or 0, reverse=True)
            notifier.send(to_notify)
            for record in to_notify:
                record.status = JobStatus.notified.value
            session.commit()

    return result
