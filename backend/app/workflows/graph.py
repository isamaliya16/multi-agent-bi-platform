"""The LangGraph workflow. Every node is short and checkpointed so a run can stop and resume."""
from datetime import datetime, timezone
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from sqlalchemy import select

from app.agents import data_analyst, orchestrator, report_generator, research, reviewer, security, strategy
from app.agents.base import Runtime
from app.database import models as m
from app.database.db import new_session
from app.services.common import audit
from app.services.reports import to_html

MAX_REVISIONS = 3


def merge(a: dict, b: dict) -> dict:
    return {**(a or {}), **(b or {})}


def extend(a: list, b: list) -> list:
    return list(dict.fromkeys((a or []) + (b or [])))


class State(TypedDict, total=False):
    workflow_id: str
    org_id: str
    user_id: str
    title: str
    request: str
    settings: dict
    blocked: str
    needs_human: bool
    plan: dict
    dataset_id: str | None
    text_ids: list
    analysis: dict
    results: Annotated[dict, merge]
    evidence: Annotated[dict, merge]
    limitations: Annotated[list, extend]
    attempts: dict
    feedback: dict
    retry: list
    review: dict
    results_override: dict
    report_id: str
    needs_approval: bool
    decision: dict
    approver_feedback: str
    revisions: int


def gatherers(plan: dict) -> list[str]:
    nodes = (["analyse"] if plan["needs_data"] else [])
    return nodes + (["research"] if plan["needs_documents"] or plan["needs_research"] else [])


def after_review(state: State):
    if not state.get("retry"):
        return "report"
    nodes = {"data_analyst": "analyse", "research": "research"}
    return [nodes[a] for a in state["retry"] if a in nodes] or "strategy"


def approval(state: State) -> dict:
    with new_session() as db:  # idempotent: this node runs again from the top when resumed
        key = f"{state['workflow_id']}:{state['report_id']}"
        if not db.scalar(select(m.Approval.id).where(m.Approval.idempotency_key == key)):
            db.add(m.Approval(org_id=state["org_id"], workflow_id=state["workflow_id"],
                              report_id=state["report_id"], idempotency_key=key))
            db.commit()
    decision = interrupt({"report_id": state["report_id"]})
    out = {"decision": decision}
    if decision["action"] == "modify":
        out |= {"approver_feedback": decision.get("feedback", ""), "revisions": state.get("revisions", 0) + 1}
    return out


def after_approval(state: State) -> str:
    action = state["decision"]["action"]
    if action == "modify":
        return "report" if state["revisions"] <= MAX_REVISIONS else "reject"
    return "publish" if action == "approve" else "reject"


def publish(state: State) -> dict:
    with new_session() as db:
        report = db.get(m.Report, state["report_id"], with_for_update=True)
        if report.status == "pending_approval":  # idempotent: publishing twice has no effect
            report.status = "published"
            report.published_at = datetime.now(timezone.utc)
            report.html = to_html(report.content, draft=False)
            audit(db, state["org_id"], state["decision"].get("approver"), "report.published", report.id)
        db.commit()
    return {}


def reject(state: State) -> dict:
    with new_session() as db:
        db.get(m.Report, state["report_id"]).status = "rejected"
        db.commit()
    return {}


def build(rt: Runtime, checkpointer):
    def node(fn):
        def wrapped(state: State):
            rt.guard(state["workflow_id"])
            return fn(rt, state)
        return wrapped

    g = StateGraph(State)
    g.add_node("security", node(security.run))
    g.add_node("plan", node(orchestrator.run))
    g.add_node("analyse", node(data_analyst.run))
    g.add_node("research", node(research.run))
    g.add_node("strategy", node(strategy.run))
    g.add_node("review", node(reviewer.run))
    g.add_node("report", node(report_generator.run))
    g.add_node("approval", approval)
    g.add_node("publish", publish)
    g.add_node("reject", reject)
    g.add_edge(START, "security")
    g.add_conditional_edges("security", lambda s: END if s.get("blocked") else "plan", ["plan", END])
    g.add_conditional_edges("plan", lambda s: gatherers(s["plan"]), ["analyse", "research"])  # parallel
    g.add_edge("analyse", "strategy")  # both branches finish in one step, so strategy runs once
    g.add_edge("research", "strategy")
    g.add_edge("strategy", "review")
    g.add_conditional_edges("review", after_review, ["analyse", "research", "strategy", "report"])
    g.add_conditional_edges("report", lambda s: "approval" if s["needs_approval"] else END, ["approval", END])
    g.add_conditional_edges("approval", after_approval, ["report", "publish", "reject"])
    g.add_edge("publish", END)
    g.add_edge("reject", END)
    return g.compile(checkpointer=checkpointer)
