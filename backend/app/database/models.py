import uuid
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, String,
                        Table, Text, UniqueConstraint, func, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    type_annotation_map = {dict: JSON, list: JSON, datetime: DateTime(timezone=True)}


class Row(Base):
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(default=now, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now, server_default=func.now())


def fk(target: str, **kw):
    return mapped_column(String(36), ForeignKey(target, ondelete=kw.pop("ondelete", "CASCADE")), **kw)


class Organization(Row):
    __tablename__ = "organizations"
    name: Mapped[str] = mapped_column(String(120), unique=True)


class Department(Row):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("org_id", "name"),)
    org_id: Mapped[str] = fk("organizations.id")
    name: Mapped[str] = mapped_column(String(120))


role_permissions = Table(
    "role_permissions", Base.metadata,
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True))
user_roles = Table(
    "user_roles", Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True))


class Permission(Row):
    __tablename__ = "permissions"
    code: Mapped[str] = mapped_column(String(60), unique=True)


class Role(Row):
    __tablename__ = "roles"
    name: Mapped[str] = mapped_column(String(40), unique=True)
    permissions: Mapped[list[Permission]] = relationship(secondary=role_permissions, lazy="selectin")


class User(Row):
    __tablename__ = "users"
    org_id: Mapped[str] = fk("organizations.id", index=True)
    department_id: Mapped[str | None] = fk("departments.id", nullable=True, ondelete="SET NULL")
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)
    roles: Mapped[list[Role]] = relationship(secondary=user_roles, lazy="selectin")

    @property
    def permissions(self) -> set[str]:
        return {p.code for r in self.roles for p in r.permissions}

    @property
    def role_names(self) -> list[str]:
        return sorted(r.name for r in self.roles)


class Agent(Row):
    __tablename__ = "agents"
    name: Mapped[str] = mapped_column(String(40), unique=True)
    role: Mapped[str] = mapped_column(String(120))
    responsibilities: Mapped[list] = mapped_column(default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Workflow(Row):
    __tablename__ = "workflows"
    __table_args__ = (Index("ix_workflows_org_status", "org_id", "status", "created_at"),)
    org_id: Mapped[str] = fk("organizations.id")
    department_id: Mapped[str | None] = fk("departments.id", nullable=True, ondelete="SET NULL")
    user_id: Mapped[str] = fk("users.id")
    title: Mapped[str] = mapped_column(String(200))
    request: Mapped[str] = mapped_column(Text)
    settings: Mapped[dict] = mapped_column(default=dict)
    # draft, queued, running, awaiting_approval, completed, failed, cancelled, rejected, blocked
    status: Mapped[str] = mapped_column(String(30), default="draft")
    intent: Mapped[str | None] = mapped_column(String(60))
    error: Mapped[str | None] = mapped_column(Text)
    llm_calls: Mapped[int] = mapped_column(Integer, default=0)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class WorkflowTask(Row):
    __tablename__ = "workflow_tasks"
    __table_args__ = (UniqueConstraint("workflow_id", "task_key"),)
    workflow_id: Mapped[str] = fk("workflows.id")
    task_key: Mapped[str] = mapped_column(String(40))
    agent: Mapped[str] = mapped_column(String(40))
    objective: Mapped[str] = mapped_column(Text)
    depends_on: Mapped[list] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempt: Mapped[int] = mapped_column(Integer, default=0)


class TaskDependency(Base):
    __tablename__ = "task_dependencies"
    task_id: Mapped[str] = fk("workflow_tasks.id", primary_key=True)
    depends_on_id: Mapped[str] = fk("workflow_tasks.id", primary_key=True)


class PromptTemplate(Row):
    __tablename__ = "prompt_templates"
    __table_args__ = (UniqueConstraint("org_id", "name"),)
    org_id: Mapped[str] = fk("organizations.id")
    agent: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="")


class PromptVersion(Row):
    __tablename__ = "prompt_versions"
    __table_args__ = (
        UniqueConstraint("template_id", "version"),
        Index("uq_one_active_version", "template_id", unique=True, postgresql_where=text("active")),
    )
    template_id: Mapped[str] = fk("prompt_templates.id")
    version: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, default="")
    body: Mapped[dict] = mapped_column(JSON)
    checksum: Mapped[str] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(Boolean, default=False)


class AgentExecution(Row):
    __tablename__ = "agent_executions"
    __table_args__ = (Index("ix_exec_agent", "agent", "created_at"),)
    org_id: Mapped[str] = fk("organizations.id", index=True)
    workflow_id: Mapped[str | None] = fk("workflows.id", nullable=True, index=True)
    task_key: Mapped[str | None] = mapped_column(String(40))
    agent: Mapped[str] = mapped_column(String(40))
    prompt_version_id: Mapped[str | None] = fk("prompt_versions.id", nullable=True, ondelete="SET NULL")
    model: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20))
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[float] = mapped_column(Float, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    output: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)


class ToolCall(Row):
    __tablename__ = "tool_calls"
    org_id: Mapped[str] = fk("organizations.id", index=True)
    workflow_id: Mapped[str | None] = fk("workflows.id", nullable=True, index=True)
    agent: Mapped[str] = mapped_column(String(40))
    tool: Mapped[str] = mapped_column(String(60))
    arguments: Mapped[dict] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(20))
    detail: Mapped[str | None] = mapped_column(Text)


class Document(Row):
    __tablename__ = "documents"
    __table_args__ = (Index("ix_documents_org_sha", "org_id", "sha256"),)
    org_id: Mapped[str] = fk("organizations.id")
    department_id: Mapped[str | None] = fk("departments.id", nullable=True, ondelete="SET NULL")
    user_id: Mapped[str] = fk("users.id")
    filename: Mapped[str] = mapped_column(String(255))
    kind: Mapped[str] = mapped_column(String(10))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(200))
    flags: Mapped[list] = mapped_column(default=list)


class DocumentChunk(Row):
    __tablename__ = "document_chunks"
    document_id: Mapped[str] = fk("documents.id", index=True)
    position: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String(60))
    text: Mapped[str] = mapped_column(Text)


Index("ix_chunks_fts", func.to_tsvector(text("'english'"), DocumentChunk.text), postgresql_using="gin")


class WorkflowDocument(Base):
    __tablename__ = "workflow_documents"
    workflow_id: Mapped[str] = fk("workflows.id", primary_key=True)
    document_id: Mapped[str] = fk("documents.id", primary_key=True)


class Evidence(Row):
    __tablename__ = "evidence"
    workflow_id: Mapped[str] = fk("workflows.id", index=True)
    key: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    value: Mapped[dict | None] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(Text)


class Report(Row):
    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("workflow_id", "version"),
                      Index("ix_reports_org", "org_id", "created_at"))
    org_id: Mapped[str] = fk("organizations.id")
    workflow_id: Mapped[str] = fk("workflows.id")
    version: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[dict] = mapped_column(JSON)
    html: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="draft")  # draft, pending_approval, published, rejected
    published_at: Mapped[datetime | None]


class Approval(Row):
    __tablename__ = "approvals"
    org_id: Mapped[str] = fk("organizations.id", index=True)
    workflow_id: Mapped[str] = fk("workflows.id", index=True)
    report_id: Mapped[str] = fk("reports.id")
    action: Mapped[str] = mapped_column(String(40), default="publish_report")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    feedback: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[str | None] = fk("users.id", nullable=True, ondelete="SET NULL")
    decided_at: Mapped[datetime | None]
    idempotency_key: Mapped[str] = mapped_column(String(100), unique=True)


class Job(Row):
    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_status", "status", "created_at"),
                      Index("uq_one_live_job", "workflow_id", unique=True,
                            postgresql_where=text("status in ('queued','running')")))
    workflow_id: Mapped[str] = fk("workflows.id")
    kind: Mapped[str] = mapped_column(String(20), default="run")  # run | resume
    payload: Mapped[dict] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(Text)


class EvaluationRun(Row):
    __tablename__ = "evaluation_runs"
    org_id: Mapped[str] = fk("organizations.id", index=True)
    agent: Mapped[str] = mapped_column(String(40))
    dataset_version: Mapped[str] = mapped_column(String(64))
    prompt_version_ids: Mapped[list] = mapped_column(default=list)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    summary: Mapped[dict] = mapped_column(default=dict)


class EvaluationResult(Row):
    __tablename__ = "evaluation_results"
    run_id: Mapped[str] = fk("evaluation_runs.id", index=True)
    prompt_version_id: Mapped[str] = fk("prompt_versions.id", index=True)
    case_id: Mapped[str] = mapped_column(String(80))
    passed: Mapped[bool] = mapped_column(Boolean)
    score: Mapped[float] = mapped_column(Float)
    checks: Mapped[dict] = mapped_column(default=dict)
    output: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)


class AuditLog(Row):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_org", "org_id", "created_at"),)
    org_id: Mapped[str] = fk("organizations.id")
    actor_id: Mapped[str | None] = fk("users.id", nullable=True, ondelete="SET NULL")
    action: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(String(100), default="")
    detail: Mapped[dict] = mapped_column(default=dict)
