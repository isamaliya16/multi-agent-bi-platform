from app.agents.base import Runtime, log_tool, set_task, Stop
from app.core.config import get_settings
from app.database import models as m
from app.database.db import new_session
from app.schemas.agent import Narrative
from app.services import files
from app.tools.analysis import AnalysisError, analyse, load


def run(rt: Runtime, state: dict) -> dict:
    set_task(state["workflow_id"], "analysis", "running")
    with new_session() as db:
        doc = db.get(m.Document, state["dataset_id"])
    if doc is None:
        raise Stop("The dataset was deleted before it could be analysed")
    overrides = {k: state["settings"].get(k) for k in ("date_column", "value_column")}
    period = state["settings"].get("period") or state["plan"]["period"]
    args = {"file_id": doc.id, "period": period, **{k: v for k, v in overrides.items() if v}}
    try:
        result = analyse(load(doc.kind, files.read(doc), get_settings().max_rows), period, overrides)
    except AnalysisError as exc:
        log_tool(state, "data_analyst", "analyse_dataset", args, "failed", str(exc))
        set_task(state["workflow_id"], "analysis", "failed")
        raise Stop(str(exc))
    log_tool(state, "data_analyst", "analyse_dataset", args, "ok")
    evidence = {f"m:{k}": {"kind": "metric", "description": v["label"], "value": v["value"], "unit": v["unit"],
                           "source": doc.filename} for k, v in result["metrics"].items()}
    narrative = rt.call(state, "data_analyst", Narrative, {
        "objective": state["plan"]["objective"],
        "metrics": {k: [e["description"], e["value"], e["unit"]] for k, e in evidence.items()},
        "tables": result["tables"][:8], "data_limitations": result["limitations"],
        "reviewer_feedback": state.get("feedback", {}).get("data_analyst")}, "analysis")
    set_task(state["workflow_id"], "analysis", "completed")
    return {"results": {"data_analyst": narrative.model_dump()}, "evidence": evidence,
            "analysis": {k: result[k] for k in ("tables", "charts", "series", "limitations", "profile")}
            | {"compared": result.get("compared")}}
