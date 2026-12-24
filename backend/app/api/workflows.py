from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import current_user, page, require
from app.api.files import owned
from app.api.util import ok, paginate, row
from app.core.security import RateLimiter
from app.core.text import clean
from app.database import models as m
from app.database.db import get_db
from app.services import reports
from app.services.common import audit, scoped

router = APIRouter()
submit_limiter = RateLimiter()


class Input(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def strip_control_characters(cls, data):
        return clean(data)


class Options(Input):
    model_config = ConfigDict(extra="forbid")
    period: str | None = Field(default=None, pattern="^(month|quarter)$")
    date_column: str | None = Field(default=None, max_length=100)
    value_column: str | None = Field(default=None, max_length=100)
    allow_research: bool = True
    publish: bool = True


class NewWorkflow(Input):
    title: str = Field(min_length=3, max_length=200)
    request: str = Field(min_length=10, max_length=4000)
    file_ids: list[str] = Field(default_factory=list, max_length=10)
    settings: Options = Field(default_factory=Options)
    start: bool = True


class Decision(Input):
    action: str = Field(pattern="^(approve|reject|modify)$")
    feedback: str = Field(default="", max_length=2000)


def get_workflow(db: Session, user: m.User, workflow_id: str, lock: bool = False) -> m.Workflow:
    query = scoped(select(m.Workflow).where(m.Workflow.id == workflow_id), m.Workflow, user)
    w = db.scalars(query.with_for_update() if lock else query).first()
    if not w:
        raise HTTPException(404, "Workflow not found")
    return w


def enqueue(db: Session, w: m.Workflow, kind: str = "run", payload: dict | None = None):
    w.status, w.error, w.finished_at = "queued", None, None
    db.add(m.Job(workflow_id=w.id, kind=kind, payload=payload or {}))


@router.post("/workflows", status_code=201, tags=["workflows"])
def create(body: NewWorkflow, user: m.User = Depends(require("workflow:create")), db: Session = Depends(get_db)):
    if not submit_limiter.allow(user.id, 20):
        raise HTTPException(429, "Too many requests, try again in a minute")
    docs = [owned(db, user, i) for i in dict.fromkeys(body.file_ids)]
    w = m.Workflow(org_id=user.org_id, department_id=user.department_id, user_id=user.id, title=body.title,
                   request=body.request, settings=body.settings.model_dump())
    db.add(w)
    db.flush()
    db.add_all(m.WorkflowDocument(workflow_id=w.id, document_id=d.id) for d in docs)
    if body.start:
        enqueue(db, w)
    audit(db, user.org_id, user.id, "workflow.created", w.id)
    db.commit()
    return ok(row(w))


@router.get("/workflows", tags=["workflows"])
def history(status: str | None = None, user: m.User = Depends(current_user), db: Session = Depends(get_db),
            paging=Depends(page)):
    query = scoped(select(m.Workflow), m.Workflow, user)
    if status:
        query = query.where(m.Workflow.status == status)
    return paginate(db, query, m.Workflow.created_at.desc(), paging)


@router.get("/workflows/{workflow_id}", tags=["workflows"])
def detail(workflow_id: str, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    w = get_workflow(db, user, workflow_id)

    def many(model, order):
        return [row(x) for x in db.scalars(select(model).where(model.workflow_id == w.id).order_by(order))]

    approval = db.scalars(select(m.Approval).where(m.Approval.workflow_id == w.id)
                          .order_by(m.Approval.created_at.desc())).first()
    return ok(row(w) | {
        "tasks": many(m.WorkflowTask, m.WorkflowTask.created_at),
        "executions": [row(e, "output") for e in db.scalars(select(m.AgentExecution).where(
            m.AgentExecution.workflow_id == w.id).order_by(m.AgentExecution.created_at))],
        "tool_calls": many(m.ToolCall, m.ToolCall.created_at),
        "evidence": many(m.Evidence, m.Evidence.key),
        "reports": [row(r, "html", "content") for r in db.scalars(select(m.Report).where(
            m.Report.workflow_id == w.id).order_by(m.Report.version))],
        "approval": row(approval) if approval else None,
    })


@router.post("/workflows/{workflow_id}/start", tags=["workflows"])
def start(workflow_id: str, user: m.User = Depends(require("workflow:create")), db: Session = Depends(get_db)):
    w = get_workflow(db, user, workflow_id, lock=True)
    if w.status != "draft":
        raise HTTPException(409, f"Only a draft can be started (status is {w.status})")
    enqueue(db, w)
    db.commit()
    return ok(row(w))


@router.post("/workflows/{workflow_id}/cancel", tags=["workflows"])
def cancel(workflow_id: str, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    w = get_workflow(db, user, workflow_id, lock=True)
    if w.status not in {"draft", "queued", "running", "awaiting_approval"}:
        raise HTTPException(409, f"A {w.status} workflow cannot be cancelled")
    w.status, w.finished_at = "cancelled", datetime.now(timezone.utc)
    db.execute(update(m.Job).where(m.Job.workflow_id == w.id, m.Job.status == "queued").values(status="done"))
    db.execute(update(m.Approval).where(m.Approval.workflow_id == w.id, m.Approval.status == "pending")
               .values(status="cancelled"))
    db.execute(update(m.Report).where(m.Report.workflow_id == w.id, m.Report.status == "pending_approval")
               .values(status="cancelled"))
    audit(db, user.org_id, user.id, "workflow.cancelled", w.id)
    db.commit()
    return ok(row(w))


@router.post("/workflows/{workflow_id}/resume", tags=["workflows"])
def resume(workflow_id: str, user: m.User = Depends(require("workflow:create")), db: Session = Depends(get_db)):
    w = get_workflow(db, user, workflow_id, lock=True)
    if w.status != "failed":
        raise HTTPException(409, "Only a failed workflow can be resumed")
    if db.scalar(select(m.Job.id).where(m.Job.workflow_id == w.id, m.Job.status.in_(["queued", "running"]))):
        raise HTTPException(409, "The workflow is already being processed")
    # a person asking to resume gets a fresh budget
    w.llm_calls = 0
    w.input_tokens = w.output_tokens = 0
    enqueue(db, w)
    audit(db, user.org_id, user.id, "workflow.resumed", w.id)
    db.commit()
    return ok(row(w))


@router.post("/workflows/{workflow_id}/decision", tags=["approval"])
def decide(workflow_id: str, body: Decision, user: m.User = Depends(require("report:approve")),
           db: Session = Depends(get_db)):
    w = get_workflow(db, user, workflow_id, lock=True)  # the lock makes a double click harmless
    approval = db.scalars(select(m.Approval).where(m.Approval.workflow_id == w.id, m.Approval.status == "pending")).first()
    if w.status != "awaiting_approval" or not approval:
        raise HTTPException(409, "There is nothing waiting for approval")
    if body.action == "modify" and not body.feedback.strip():
        raise HTTPException(422, "Say what should change")
    approval.status = {"approve": "approved", "reject": "rejected", "modify": "changes_requested"}[body.action]
    approval.feedback, approval.decided_by = body.feedback, user.id
    approval.decided_at = datetime.now(timezone.utc)
    enqueue(db, w, "resume", {"action": body.action, "feedback": body.feedback, "approver": user.id})
    audit(db, user.org_id, user.id, f"approval.{approval.status}", w.id)
    db.commit()
    return ok(row(w))


def get_report(db: Session, user: m.User, report_id: str) -> m.Report:
    report = db.get(m.Report, report_id)
    if not report or report.org_id != user.org_id:
        raise HTTPException(404, "Report not found")
    get_workflow(db, user, report.workflow_id)
    return report


@router.get("/reports", tags=["reporting"])
def list_reports(user: m.User = Depends(current_user), db: Session = Depends(get_db), paging=Depends(page)):
    visible = scoped(select(m.Workflow.id), m.Workflow, user)
    query = select(m.Report).where(m.Report.workflow_id.in_(visible))
    return paginate(db, query, m.Report.created_at.desc(), paging, lambda r: row(r, "html", "content"))


@router.get("/reports/{report_id}", tags=["reporting"])
def read_report(report_id: str, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    return ok(row(get_report(db, user, report_id)))


@router.get("/reports/{report_id}/export", tags=["reporting"])
def export(report_id: str, format: str = "pdf", user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    report = get_report(db, user, report_id)
    draft = report.status != "published"
    html = reports.to_html(report.content, draft)
    makers = {"html": ("text/html", lambda: html.encode()),
              "pdf": ("application/pdf", lambda: reports.to_pdf(html)),
              "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       lambda: reports.to_docx(report.content, draft))}
    if format not in makers:
        raise HTTPException(422, "format must be html, pdf or docx")
    media, make = makers[format]
    data = make()
    audit(db, user.org_id, user.id, "report.exported", report.id, format=format, draft=draft)
    db.commit()
    return Response(data, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="report-v{report.version}.{format}"'})
