"""Prompt management and evaluation. Nothing here ever activates a prompt automatically."""
import difflib
from functools import lru_cache

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import page, require
from app.api.util import ok, paginate, row
from app.database import models as m
from app.database.db import get_db
from app.llm.provider import Provider, default_provider
from app.prompting.registry import checksum, check_body, file_prompts, template_for
from app.services import evaluation
from app.services.common import AGENTS, audit

router = APIRouter()
manage = require("prompt:manage")
evaluate = require("eval:run")


@lru_cache
def get_provider() -> Provider:
    return default_provider()


class NewVersion(BaseModel):
    description: str = Field(min_length=3, max_length=500)
    body: dict[str, str]


class Evaluate(BaseModel):
    agent: str
    version_ids: list[str] = Field(min_length=1, max_length=4)
    repeats: int = Field(default=1, ge=1, le=5)


class TryOut(BaseModel):
    inputs: dict[str, str]


def template(db: Session, org_id: str, agent: str) -> m.PromptTemplate:
    if agent not in AGENTS or not file_prompts(agent):
        raise HTTPException(404, "Unknown agent")
    return template_for(db, org_id, agent)


def version_of(db: Session, user: m.User, version_id: str) -> tuple[m.PromptVersion, m.PromptTemplate]:
    version = db.get(m.PromptVersion, version_id)
    owner = db.get(m.PromptTemplate, version.template_id) if version else None
    if not owner or owner.org_id != user.org_id:
        raise HTTPException(404, "Prompt version not found")
    return version, owner


@router.get("/prompts/{agent}", tags=["prompts"])
def versions(agent: str, user: m.User = Depends(manage), db: Session = Depends(get_db)):
    t = template(db, user.org_id, agent)
    items = db.scalars(select(m.PromptVersion).where(m.PromptVersion.template_id == t.id)
                       .order_by(m.PromptVersion.version.desc())).all()
    db.commit()
    return ok({"template": row(t), "versions": [row(v) for v in items]})


@router.post("/prompts/{agent}/versions", status_code=201, tags=["prompts"])
def create_version(agent: str, body: NewVersion, user: m.User = Depends(manage), db: Session = Depends(get_db)):
    t = template(db, user.org_id, agent)
    db.get(m.PromptTemplate, t.id, with_for_update=True)  # serialise version numbering
    try:
        check_body(body.body)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    number = db.scalar(select(func.max(m.PromptVersion.version)).where(m.PromptVersion.template_id == t.id)) or 0
    v = m.PromptVersion(template_id=t.id, version=number + 1, description=body.description, body=body.body,
                        checksum=checksum(body.body), active=False)
    db.add(v)
    db.flush()
    audit(db, user.org_id, user.id, "prompt.version_created", v.id, agent=agent)
    db.commit()
    return ok(row(v))


@router.post("/prompts/versions/{version_id}/activate", tags=["prompts"])
def activate(version_id: str, user: m.User = Depends(manage), db: Session = Depends(get_db)):
    """Activating an older version is how you roll back."""
    version, owner = version_of(db, user, version_id)
    db.get(m.PromptTemplate, owner.id, with_for_update=True)
    db.execute(update(m.PromptVersion).where(m.PromptVersion.template_id == owner.id).values(active=False))
    db.execute(update(m.PromptVersion).where(m.PromptVersion.id == version.id).values(active=True))
    audit(db, user.org_id, user.id, "prompt.activated", version.id, agent=owner.agent, version=version.version)
    db.commit()
    db.refresh(version)
    return ok(row(version))


@router.get("/prompts/compare/{first}/{second}", tags=["prompts"])
def compare(first: str, second: str, user: m.User = Depends(manage), db: Session = Depends(get_db)):
    a, _ = version_of(db, user, first)
    b, _ = version_of(db, user, second)
    keys = sorted(set(a.body) | set(b.body))
    diff = {k: list(difflib.unified_diff(a.body.get(k, "").splitlines(), b.body.get(k, "").splitlines(),
                                         f"v{a.version}", f"v{b.version}", lineterm=""))
            for k in keys if a.body.get(k) != b.body.get(k)}
    return ok(diff)


@router.post("/prompts/versions/{version_id}/test", tags=["prompts"])
def try_out(version_id: str, body: TryOut, user: m.User = Depends(evaluate), db: Session = Depends(get_db),
            provider: Provider = Depends(get_provider)):
    version, owner = version_of(db, user, version_id)
    if owner.agent not in evaluation.OUTPUTS:
        raise HTTPException(422, f"Testing is available for: {', '.join(evaluation.OUTPUTS)}")
    result = evaluation.run_case(provider, version.body, owner.agent, {"inputs": body.inputs})
    return ok(result)


@router.get("/evaluations/cases/{agent}", tags=["evaluation"])
def cases(agent: str, user: m.User = Depends(evaluate)):
    if agent not in evaluation.OUTPUTS:
        raise HTTPException(404, "No evaluation dataset for this agent")
    dataset_version, items = evaluation.load_cases(agent)
    return ok(items, dataset_version=dataset_version)


@router.post("/evaluations", status_code=202, tags=["evaluation"])
def start(body: Evaluate, background: BackgroundTasks, user: m.User = Depends(evaluate),
          db: Session = Depends(get_db), provider: Provider = Depends(get_provider)):
    if body.agent not in evaluation.OUTPUTS:
        raise HTTPException(422, f"Evaluation is available for: {', '.join(evaluation.OUTPUTS)}")
    for version_id in body.version_ids:
        if version_of(db, user, version_id)[1].agent != body.agent:
            raise HTTPException(422, "All versions must belong to the chosen agent")
    dataset_version, _ = evaluation.load_cases(body.agent)
    run = m.EvaluationRun(org_id=user.org_id, agent=body.agent, dataset_version=dataset_version,
                          prompt_version_ids=body.version_ids, status="running")
    db.add(run)
    audit(db, user.org_id, user.id, "evaluation.started", body.agent)
    db.commit()
    background.add_task(evaluation.execute, run.id, provider, body.repeats)
    return ok(row(run))


@router.get("/evaluations", tags=["evaluation"])
def runs(user: m.User = Depends(evaluate), db: Session = Depends(get_db), paging=Depends(page)):
    query = select(m.EvaluationRun).where(m.EvaluationRun.org_id == user.org_id)
    return paginate(db, query, m.EvaluationRun.created_at.desc(), paging)


@router.get("/evaluations/{run_id}", tags=["evaluation"])
def run_detail(run_id: str, user: m.User = Depends(evaluate), db: Session = Depends(get_db)):
    run = db.get(m.EvaluationRun, run_id)
    if not run or run.org_id != user.org_id:
        raise HTTPException(404, "Evaluation not found")
    results = db.scalars(select(m.EvaluationResult).where(m.EvaluationResult.run_id == run.id)
                         .order_by(m.EvaluationResult.case_id))
    return ok(row(run) | {"results": [row(r) for r in results]})
