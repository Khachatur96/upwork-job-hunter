"""PostgreSQL / SQLite storage for jobs and their status ("find by exact fields")."""

from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import JSON, DateTime, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class JobStatus(str, Enum):
    new = "new"
    filtered_out = "filtered_out"  # dropped by hard filters
    scored = "scored"  # LLM scored it, below draft threshold
    drafted = "drafted"  # good fit, proposal drafted
    notified = "notified"  # alert sent to you
    applied = "applied"
    won = "won"
    lost = "lost"
    skipped = "skipped"  # you decided not to apply


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class JobRecord(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # Upwork job id
    title: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(String(1000))
    posting: Mapped[dict] = mapped_column(JSON)  # full normalized JobPosting
    status: Mapped[str] = mapped_column(String(32), default=JobStatus.new.value, index=True)
    filter_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    score_details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    proposal_draft: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


def make_session_factory(database_url: str) -> sessionmaker[Session]:
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def known_ids(session: Session, ids: list[str]) -> set[str]:
    if not ids:
        return set()
    rows = session.scalars(select(JobRecord.id).where(JobRecord.id.in_(ids)))
    return set(rows)
