"""The LLM steps: score a job's fit, and draft a proposal. Only these two steps use Claude."""

import json
from typing import Protocol, TypeVar

import anthropic
from pydantic import BaseModel

from jobhunter.schemas import FitScore, JobPosting, ProposalDraft

T = TypeVar("T", bound=BaseModel)

SYSTEM_PROMPT = """You help a freelancer on Upwork decide which jobs to apply to.

The freelancer: senior Python backend & AI engineer (~7 years). Strong in Python, FastAPI,
Django/DRF, PostgreSQL, MongoDB, Redis, Celery, Kafka, Docker, Kubernetes, Terraform,
AWS (Certified Solutions Architect), LLMs, RAG, vector DBs, AI agents, MCP. Also React +
TypeScript. Former Python tutor. Based in Yerevan (UTC+4).

The freelancer has no Upwork reviews yet, so small quick jobs (1-3 days, $50-300) from clients who
hire often and leave reviews are especially valuable. Bigger jobs are fine when the fit is
very strong.

Judge only from the job text, the client data and the freelancer excerpts provided.
Be honest: a mediocre fit is a 4-5, not a 7. Flag risks such as off-platform payment,
unpaid trials, scraping personal data, vague scope, or unrelated stacks."""


class JobJudge(Protocol):
    def score(self, job: JobPosting, experience: list[str]) -> FitScore: ...
    def draft(self, job: JobPosting, experience: list[str], fit: FitScore) -> ProposalDraft: ...


class LLMError(RuntimeError):
    pass


def _strict_schema(model: type[BaseModel]) -> dict:
    schema = model.model_json_schema()
    schema.pop("title", None)
    for prop in schema.get("properties", {}).values():
        prop.pop("title", None)
    return schema


def _job_block(job: JobPosting) -> str:
    c = job.client
    pay = (
        f"fixed ${job.budget:.0f}" if job.budget is not None
        else f"hourly ${job.hourly_min or '?'}-{job.hourly_max or '?'}"
    )
    return (
        f"<job>\nTitle: {job.title}\nPay: {pay}\nSkills: {', '.join(job.skills)}\n"
        f"Proposals: up to {job.proposals_max}\n"
        f"Client: {c.country}, rating {c.rating}, {c.total_hires} hires, ${c.total_spent:.0f} spent\n\n"
        f"{job.description}\n</job>"
    )


def _experience_block(experience: list[str]) -> str:
    joined = "\n\n---\n\n".join(experience) or "(no profile material indexed)"
    return f"<freelancer_experience>\n{joined}\n</freelancer_experience>"


class ClaudeJudge:
    def __init__(self, model: str, effort: str = "medium", client: anthropic.Anthropic | None = None):
        self.client = client or anthropic.Anthropic()
        self.model = model
        self.effort = effort

    def _ask(self, prompt: str, out: type[T]) -> T:
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            # If a safety classifier declines, the API retries on a fallback model in the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM_PROMPT,
            output_config={
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": _strict_schema(out)},
            },
            messages=[{"role": "user", "content": prompt}],
        )
        if response.stop_reason == "refusal":
            raise LLMError(f"model declined (request {response._request_id})")
        if response.stop_reason == "max_tokens":
            raise LLMError("response cut off at max_tokens")
        text = next(b.text for b in response.content if b.type == "text")
        return out.model_validate(json.loads(text))

    def score(self, job: JobPosting, experience: list[str]) -> FitScore:
        prompt = (
            f"{_job_block(job)}\n\n{_experience_block(experience)}\n\n"
            "Score how well this job fits the freelancer (0-10), say whether it is a small "
            "review-building job or a large one, list risks, and name the experience to highlight."
        )
        return self._ask(prompt, FitScore)

    def draft(self, job: JobPosting, experience: list[str], fit: FitScore) -> ProposalDraft:
        prompt = (
            f"{_job_block(job)}\n\n{_experience_block(experience)}\n\n"
            f"Highlight: {', '.join(fit.relevant_experience)}\n\n"
            "Write a short Upwork proposal in the freelancer's voice. Open with the client's "
            "problem, not with 'I am'. Mention one concrete relevant project from the excerpts "
            "(never invent experience). Propose a first step. Plain text, under 180 words. "
            "Add 1-3 clarifying questions."
        )
        return self._ask(prompt, ProposalDraft)
