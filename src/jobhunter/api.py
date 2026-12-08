"""FastAPI: list jobs, trigger a scan, paste a job by hand, update status (applied/won/lost)."""

from dataclasses import asdict
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from jobhunter.config import get_settings
from jobhunter.db import JobRecord, JobStatus
from jobhunter.llm import LLMError
from jobhunter.pipeline import ScanResult, process_job, run_scan
from jobhunter.schemas import JobPosting
from jobhunter.wiring import App, build_app

_app_state: App | None = None


def get_app() -> App:
    global _app_state
    if _app_state is None:
        _app_state = build_app(get_settings())
    return _app_state


api = FastAPI(title="Upwork Job Hunter")


class JobOut(BaseModel):
    id: str
    title: str
    url: str
    status: str
    score: int | None
    filter_reason: str | None
    score_details: dict | None
    proposal_draft: str | None
    created_at: datetime


class StatusUpdate(BaseModel):
    status: JobStatus


def _out(r: JobRecord) -> JobOut:
    return JobOut(
        id=r.id, title=r.title, url=r.url, status=r.status, score=r.score,
        filter_reason=r.filter_reason, score_details=r.score_details,
        proposal_draft=r.proposal_draft, created_at=r.created_at,
    )


@api.get("/jobs", response_model=list[JobOut])
def list_jobs(status: JobStatus | None = None, min_score: int | None = None, limit: int = 50,
              app: App = Depends(get_app)):
    q = select(JobRecord).order_by(JobRecord.created_at.desc()).limit(limit)
    if status:
        q = q.where(JobRecord.status == status.value)
    if min_score is not None:
        q = q.where(JobRecord.score >= min_score)
    with app.session_factory() as s:
        return [_out(r) for r in s.scalars(q)]


@api.post("/scan")
def scan(app: App = Depends(get_app)) -> dict:
    result = run_scan(app.source, app.session_factory, app.settings, app.store, app.judge, app.notifier)
    return asdict(result)


@api.post("/jobs/manual", response_model=JobOut)
def add_manual_job(job: JobPosting, app: App = Depends(get_app)):
    """Paste a job you found yourself; it goes through the same filter/score/draft steps."""
    with app.session_factory() as s:
        if s.get(JobRecord, job.id):
            raise HTTPException(409, "job already tracked")
        try:
            record = process_job(job, s, app.settings, app.store, app.judge, ScanResult())
        except LLMError as e:
            raise HTTPException(502, f"scoring failed: {e}")
        s.commit()
        return _out(record)


@api.patch("/jobs/{job_id}", response_model=JobOut)
def update_status(job_id: str, body: StatusUpdate, app: App = Depends(get_app)):
    with app.session_factory() as s:
        record = s.get(JobRecord, job_id)
        if not record:
            raise HTTPException(404, "job not found")
        record.status = body.status.value
        s.commit()
        return _out(record)
