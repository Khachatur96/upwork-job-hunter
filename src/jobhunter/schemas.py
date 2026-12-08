"""Plain data shapes shared across the app (not DB tables)."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class JobType(str, Enum):
    fixed = "fixed"
    hourly = "hourly"


class Client(BaseModel):
    country: str | None = None
    rating: float | None = None  # average score freelancers gave this client
    total_hires: int = 0
    total_spent: float = 0.0
    payment_verified: bool = False


class JobPosting(BaseModel):
    """A job as returned by any JobSource, normalized."""

    id: str
    title: str
    description: str
    url: str
    job_type: JobType
    budget: float | None = None  # fixed-price budget
    hourly_min: float | None = None
    hourly_max: float | None = None
    proposals_max: int | None = None  # upper bound of Upwork's proposals tier, e.g. "5 to 10" -> 10
    published_at: datetime
    skills: list[str] = Field(default_factory=list)
    client: Client = Field(default_factory=Client)
    total_hired: int = 0
    total_offered: int = 0

    def short_text(self) -> str:
        """Compact text used for embedding search and LLM prompts."""
        skills = ", ".join(self.skills)
        return f"{self.title}\nSkills: {skills}\n\n{self.description}"


# ---- LLM output shapes (strict: extra fields forbidden -> additionalProperties: false) ----

class FitScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: int = Field(description="Fit from 0 (no fit) to 10 (perfect fit)")
    job_size: str = Field(description="'small' (1-3 days, review-building) or 'large'")
    reason: str = Field(description="One or two sentences on why it fits or not")
    risks: list[str] = Field(description="Red flags or concerns; empty list if none")
    relevant_experience: list[str] = Field(
        description="Which of the freelancer's projects/skills to highlight"
    )


class ProposalDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cover_letter: str = Field(description="Proposal text, under 180 words, plain text")
    questions_for_client: list[str] = Field(description="1-3 smart clarifying questions")
