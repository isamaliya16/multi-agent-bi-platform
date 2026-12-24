"""Turns the model's plan into a validated task graph. Code, not the model, has the last word."""
from sqlalchemy import delete, select

from app.agents.base import Runtime, Stop
from app.database import models as m
from app.database.db import new_session
from app.schemas.agent import PlanDraft
from app.tools import search


def run(rt: Runtime, state: dict) -> dict:
    with new_session() as db:
        docs = db.scalars(select(m.Document).join(m.WorkflowDocument, m.WorkflowDocument.document_id == m.Document.id)
                          .where(m.WorkflowDocument.workflow_id == state["workflow_id"])
                          .order_by(m.Document.created_at)).all()
    datasets = [d for d in docs if d.kind in {"csv", "xlsx"}]
    texts = [d for d in docs if d.kind in {"pdf", "docx", "txt"}]
    draft = rt.call(state, "orchestrator", PlanDraft,
                    {"request": state["request"], "attached_files": [f"{d.filename} ({d.kind})" for d in docs]}, "plan")
    plan, limits = draft.model_dump(), []
    plan["needs_data"] = bool(datasets)
    plan["needs_documents"] = bool(texts)
    if state["settings"].get("allow_research") is False:
        plan["needs_research"] = False
    elif plan["needs_research"] and not search.configured():
        plan["needs_research"] = False
        limits.append("External research was needed but no search provider is configured, so none was done.")
    if draft.needs_data and not datasets:
        limits.append("The request refers to data but no CSV or XLSX file was attached.")
    if not (plan["needs_data"] or plan["needs_documents"] or plan["needs_research"]):
        raise Stop("There is nothing to analyse. Attach a data file or document, or configure web research.")
    if len(datasets) > 1:
        limits.append(f"Only the first dataset ({datasets[0].filename}) was analysed.")
    if any(d.flags for d in texts):
        limits.append("A document contains text that looks like instructions. It was treated as data only.")

    tasks = []
    if plan["needs_data"]:
        tasks.append(("analysis", "data_analyst", "Analyse the dataset", []))
    if plan["needs_documents"] or plan["needs_research"]:
        tasks.append(("research", "research", "Review documents and sources", []))
    gathered = [t[0] for t in tasks]
    if plan["needs_strategy"]:
        tasks.append(("strategy", "strategy", "Recommend actions", gathered))
    tasks.append(("review", "reviewer", "Check evidence and completeness", ["strategy"] if plan["needs_strategy"] else gathered))
    tasks.append(("report", "report_generator", "Write the report", ["review"]))

    with new_session() as db:
        w = db.get(m.Workflow, state["workflow_id"])
        w.intent = plan["intent"]
        db.execute(delete(m.WorkflowTask).where(m.WorkflowTask.workflow_id == w.id))
        rows = {}
        for key, agent, objective, deps in tasks:
            rows[key] = m.WorkflowTask(workflow_id=w.id, task_key=key, agent=agent, objective=objective, depends_on=deps)
            db.add(rows[key])
        db.flush()
        for key, _, _, deps in tasks:
            db.add_all(m.TaskDependency(task_id=rows[key].id, depends_on_id=rows[d].id) for d in deps)
        db.commit()
    return {"plan": plan, "limitations": limits, "needs_human": bool(state.get("needs_human") or any(d.flags for d in texts)),
            "dataset_id": datasets[0].id if datasets else None, "text_ids": [d.id for d in texts]}
