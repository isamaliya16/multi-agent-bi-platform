"""Shared runtime: budgets, cancellation, prompts, retries and the execution log."""
from datetime import datetime, timezone

from sqlalchemy import update

from app.core.config import get_settings
from app.database import models as m
from app.database.db import new_session
from app.llm.provider import LLMError, Provider, Usage, structured
from app.policy.guard import mask_pii
from app.prompting.registry import active_version, render, untrusted


class Stop(Exception):
    """Ends a run with the given workflow status. The checkpoint is kept, so it can be resumed."""

    def __init__(self, message: str, status: str = "failed"):
        super().__init__(message)
        self.status = status


class Runtime:
    def __init__(self, provider: Provider):
        self.provider = provider

    def guard(self, workflow_id: str) -> None:
        s = get_settings()
        with new_session() as db:
            w = db.get(m.Workflow, workflow_id)
            if w.status == "cancelled":
                raise Stop("Cancelled by user", "cancelled")
            if w.llm_calls >= s.max_llm_calls:
                raise Stop("The workflow reached its model call limit")
            if w.input_tokens + w.output_tokens >= s.max_workflow_tokens:
                raise Stop("The workflow reached its token budget")

    def call(self, state: dict, agent: str, output, payload: dict, task_key: str):
        """Run one agent step. `payload` values are passed to the model as untrusted data."""
        s = get_settings()
        workflow_id, org_id = state["workflow_id"], state["org_id"]
        user = "\n\n".join(untrusted(k, v) for k, v in payload.items() if v not in (None, "", [], {}))
        user = mask_pii(user)
        with new_session() as db:
            version = active_version(db, org_id, agent)
            db.commit()
        error = ""
        for attempt in range(1, s.max_task_retries + 2):
            self.guard(workflow_id)
            usage, result = Usage(), None
            try:
                result = structured(self.provider, render(version.body), user, output, usage)
            except LLMError as exc:
                error = str(exc)
            with new_session() as db:
                db.add(m.AgentExecution(
                    org_id=org_id, workflow_id=workflow_id, task_key=task_key, agent=agent,
                    prompt_version_id=version.id, model=self.provider.model,
                    status="completed" if result else "failed", attempt=attempt,
                    input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                    latency_ms=usage.latency_ms, error=None if result else error,
                    output=result.model_dump() if result else None,
                    cost=usage.input_tokens / 1000 * s.llm_cost_per_1k_input
                    + usage.output_tokens / 1000 * s.llm_cost_per_1k_output))
                db.execute(update(m.Workflow).where(m.Workflow.id == workflow_id).values(
                    llm_calls=m.Workflow.llm_calls + usage.calls,
                    input_tokens=m.Workflow.input_tokens + usage.input_tokens,
                    output_tokens=m.Workflow.output_tokens + usage.output_tokens))
                db.commit()
            if result:
                return result
        raise Stop(f"{agent} failed: {error}")


def set_task(workflow_id: str, key: str, status: str) -> None:
    with new_session() as db:
        values = {"status": status, "updated_at": datetime.now(timezone.utc)}
        if status == "running":
            values["attempt"] = m.WorkflowTask.attempt + 1
        db.execute(update(m.WorkflowTask).where(
            m.WorkflowTask.workflow_id == workflow_id, m.WorkflowTask.task_key == key).values(**values))
        db.commit()


def log_tool(state: dict, agent: str, tool: str, arguments: dict, status: str, detail: str | None = None) -> None:
    with new_session() as db:
        db.add(m.ToolCall(org_id=state["org_id"], workflow_id=state["workflow_id"], agent=agent, tool=tool,
                          arguments=arguments, status=status, detail=detail))
        db.commit()
