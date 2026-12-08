import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import chromadb
import pytest
from chromadb import Documents, EmbeddingFunction, Embeddings

from jobhunter.config import Settings
from jobhunter.db import make_session_factory
from jobhunter.profile_store import ProfileStore
from jobhunter.schemas import Client, FitScore, JobPosting, JobType, ProposalDraft

ROOT = Path(__file__).resolve().parent.parent


class WordHashEmbedding(EmbeddingFunction):
    """Tiny offline embedding: bag of hashed words. Good enough to rank by shared words."""

    def __init__(self):
        pass

    def __call__(self, input: Documents) -> Embeddings:
        out = []
        for text in input:
            vec = [0.0] * 64
            for word in text.lower().split():
                vec[int(hashlib.md5(word.strip(".,:()").encode()).hexdigest(), 16) % 64] += 1.0
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            out.append([v / norm for v in vec])  # unit length, so L2 distance ranks by overlap
        return out

    @staticmethod
    def name() -> str:
        return "word-hash-test"

    def get_config(self) -> dict:
        return {}

    @staticmethod
    def build_from_config(config):
        return WordHashEmbedding()


class FakeJudge:
    """Scores by keyword so tests need no API calls."""

    def __init__(self, fail_ids: set[str] | None = None):
        self.fail_ids = fail_ids or set()
        self.scored: list[str] = []
        self.drafted: list[str] = []
        self.experience_seen: dict[str, list[str]] = {}

    def score(self, job, experience):
        from jobhunter.llm import LLMError

        if job.id in self.fail_ids:
            raise LLMError("simulated failure")
        self.scored.append(job.id)
        self.experience_seen[job.id] = experience
        good = any(k in job.title.lower() for k in ("fastapi", "rag", "docker"))
        return FitScore(score=8 if good else 4, job_size="small", reason="test", risks=[],
                        relevant_experience=["test"])

    def draft(self, job, experience, fit):
        self.drafted.append(job.id)
        return ProposalDraft(cover_letter=f"Draft for {job.title}", questions_for_client=["Q?"])


class RecordingNotifier:
    def __init__(self):
        self.calls: list[list[str]] = []

    def send(self, jobs):
        self.calls.append([j.id for j in jobs])


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        fixture_path=ROOT / "data" / "sample_jobs.json",
        profile_dir=ROOT / "profile",
    )


@pytest.fixture
def session_factory(settings):
    return make_session_factory(settings.database_url)


@pytest.fixture
def store(settings) -> ProfileStore:
    s = ProfileStore(chromadb.EphemeralClient(), WordHashEmbedding())
    s.index_directory(settings.profile_dir)
    yield s
    s.collection._client.delete_collection(s.collection.name)


def make_job(**overrides) -> JobPosting:
    base = dict(
        id="job-1",
        title="Fix FastAPI bug",
        description="Small FastAPI fix",
        url="https://www.upwork.com/jobs/~1",
        job_type=JobType.fixed,
        budget=150,
        proposals_max=5,
        published_at=datetime.now(timezone.utc) - timedelta(hours=1),
        skills=["Python", "FastAPI"],
        client=Client(country="UAE", rating=4.9, total_hires=10, total_spent=5000, payment_verified=True),
    )
    base.update(overrides)
    return JobPosting(**base)
