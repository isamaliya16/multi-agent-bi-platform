"""Contracts between agents. Anything that does not validate is rejected."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.text import clean

AgentName = Literal["orchestrator", "research", "data_analyst", "strategy", "reviewer", "report_generator", "security"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def strip_control_characters(cls, data):
        return clean(data)


class PlanDraft(Strict):
    intent: Literal["sales_analysis", "business_intelligence", "document_analysis", "research", "strategy", "other"]
    objective: str = Field(min_length=5, max_length=600)
    period: Literal["month", "quarter"] = "quarter"
    needs_data: bool
    needs_documents: bool
    needs_research: bool
    needs_strategy: bool
    research_queries: list[str] = Field(default_factory=list, max_length=3)


class Finding(Strict):
    statement: str = Field(min_length=3, max_length=800)
    evidence_ids: list[str] = Field(min_length=1, max_length=8)
    is_hypothesis: bool = False


class Narrative(Strict):
    """Output of the data analyst and research agents."""
    summary: str = Field(min_length=3, max_length=1500)
    findings: list[Finding] = Field(min_length=1, max_length=10)
    limitations: list[str] = Field(default_factory=list, max_length=8)


class Recommendation(Strict):
    problem: str
    evidence_ids: list[str] = Field(min_length=1)
    solution: str
    expected_impact: str
    difficulty: Literal["low", "medium", "high"]
    risks: str
    priority: Literal["high", "medium", "low"]


class Strategy(Strict):
    recommendations: list[Recommendation] = Field(min_length=1, max_length=8)


class Issue(Strict):
    agent: Literal["research", "data_analyst", "strategy"]
    problem: str


class Review(Strict):
    passed: bool
    issues: list[Issue] = Field(default_factory=list, max_length=8)


class ExecutiveSummary(Strict):
    summary: str = Field(min_length=10, max_length=2500)
    key_points: list[str] = Field(min_length=1, max_length=7)


class SecurityOpinion(Strict):
    suspicious: bool
    reason: str = ""


class TaskEnvelope(Strict):
    workflow_id: str
    task_id: str
    agent: AgentName
    objective: str
    depends_on: list[str] = Field(default_factory=list)
    attempt: int = 1
    feedback: str | None = None


class AgentResult(Strict):
    task_id: str
    agent: AgentName
    status: Literal["completed", "failed", "needs_input"]
    summary: str
    findings: list[Finding] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    requires_review: bool = True
