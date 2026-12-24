from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user, page, require
from app.api.util import ok, paginate, row
from app.database import models as m
from app.database.db import get_db
from app.services.common import scoped

router = APIRouter()
auditor = require("audit:read")


@router.get("/stats/overview", tags=["monitoring"])
def overview(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    visible = scoped(select(m.Workflow.id), m.Workflow, user)
    counts = dict(db.execute(select(m.Workflow.status, func.count()).where(m.Workflow.id.in_(visible))
                             .group_by(m.Workflow.status)).all())
    seconds, tokens = db.execute(select(
        func.avg(func.extract("epoch", m.Workflow.finished_at - m.Workflow.started_at))
        .filter(m.Workflow.status == "completed"),
        func.coalesce(func.sum(m.Workflow.input_tokens + m.Workflow.output_tokens), 0))
        .where(m.Workflow.id.in_(visible))).one()
    executions, cost = db.execute(select(func.count(), func.coalesce(func.sum(m.AgentExecution.cost), 0))
                                  .where(m.AgentExecution.workflow_id.in_(visible))).one()
    done, failed = counts.get("completed", 0), counts.get("failed", 0)
    return ok({"total": sum(counts.values()), "completed": done, "failed": failed,
               "running": counts.get("running", 0) + counts.get("queued", 0),
               "awaiting_approval": counts.get("awaiting_approval", 0), "by_status": counts,
               "agent_executions": executions, "tokens": int(tokens), "estimated_cost": round(float(cost), 4),
               "avg_execution_seconds": round(float(seconds), 1) if seconds is not None else None,
               "success_rate": round(done / (done + failed), 3) if done + failed else None})


def agent_stats(db: Session, org_id: str) -> dict:
    query = select(m.AgentExecution.agent, func.count(),
                   func.sum(case((m.AgentExecution.status == "completed", 1), else_=0)),
                   func.avg(m.AgentExecution.latency_ms),
                   func.sum(m.AgentExecution.input_tokens + m.AgentExecution.output_tokens)
                   ).where(m.AgentExecution.org_id == org_id).group_by(m.AgentExecution.agent)
    return {a: {"executions": n, "success_rate": round(okay / n, 3), "avg_latency_ms": round(float(lat)),
                "tokens": int(tok)} for a, n, okay, lat, tok in db.execute(query)}


@router.get("/agents", tags=["agents"])
def agents(user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    stats = agent_stats(db, user.org_id)
    busy = set(db.scalars(select(m.WorkflowTask.agent).join(m.Workflow, m.Workflow.id == m.WorkflowTask.workflow_id)
                          .where(m.Workflow.org_id == user.org_id, m.Workflow.status == "running",
                                 m.WorkflowTask.status == "running")))
    return ok([row(a) | {"status": "disabled" if not a.enabled else "busy" if a.name in busy else "idle",
                         "metrics": stats.get(a.name)} for a in db.scalars(select(m.Agent).order_by(m.Agent.name))])


@router.get("/agents/{name}", tags=["agents"])
def agent(name: str, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.scalars(select(m.Agent).where(m.Agent.name == name)).first()
    if not a:
        raise HTTPException(404, "Agent not found")
    visible = scoped(select(m.Workflow.id), m.Workflow, user)
    recent = db.scalars(select(m.AgentExecution).where(m.AgentExecution.agent == name,
                                                       m.AgentExecution.workflow_id.in_(visible))
                        .order_by(m.AgentExecution.created_at.desc()).limit(20))
    return ok(row(a) | {"metrics": agent_stats(db, user.org_id).get(name),
                        "recent": [row(e, "output") for e in recent]})


def in_scope(model, user: m.User):
    query = select(model).where(model.org_id == user.org_id)
    if "data:org" not in user.permissions:  # managers: only their department's workflows
        query = query.where(model.workflow_id.in_(scoped(select(m.Workflow.id), m.Workflow, user)))
    return query


@router.get("/audit/logs", tags=["monitoring"])
def audit_logs(user: m.User = Depends(require("user:manage")), db: Session = Depends(get_db), paging=Depends(page)):
    return paginate(db, select(m.AuditLog).where(m.AuditLog.org_id == user.org_id), m.AuditLog.created_at.desc(), paging)


@router.get("/audit/executions", tags=["monitoring"])
def executions(status: str | None = None, user: m.User = Depends(auditor), db: Session = Depends(get_db),
               paging=Depends(page)):
    query = in_scope(m.AgentExecution, user)
    if status:
        query = query.where(m.AgentExecution.status == status)
    return paginate(db, query, m.AgentExecution.created_at.desc(), paging, lambda e: row(e, "output"))


@router.get("/audit/tool-calls", tags=["monitoring"])
def tool_calls(user: m.User = Depends(auditor), db: Session = Depends(get_db), paging=Depends(page)):
    return paginate(db, in_scope(m.ToolCall, user), m.ToolCall.created_at.desc(), paging)


@router.get("/analytics", tags=["reporting"])
def analytics(report_id: str | None = None, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    """KPIs and trends from one report (the newest with data by default)."""
    visible = scoped(select(m.Workflow.id), m.Workflow, user)
    query = select(m.Report).where(m.Report.workflow_id.in_(visible), m.Report.status.not_in(["rejected", "superseded", "cancelled"]))
    if report_id:
        query = query.where(m.Report.id == report_id)
    for report in db.scalars(query.order_by(m.Report.created_at.desc()).limit(30)):
        c = report.content
        if c.get("metrics"):
            return ok({"report_id": report.id, "title": report.title, "status": report.status,
                       **{k: c.get(k, []) for k in ("metrics", "series", "tables", "recommendations", "limitations")}})
    return ok(None)
