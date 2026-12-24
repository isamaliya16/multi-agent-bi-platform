from datetime import datetime, timezone

from sqlalchemy import delete, func, select, update

from app.agents.base import Runtime, set_task
from app.agents.reviewer import allowed_numbers, unsupported_numbers
from app.database import models as m
from app.database.db import new_session
from app.schemas.agent import ExecutiveSummary
from app.services.reports import to_html

PRIORITY = {"high": 0, "medium": 1, "low": 2}


def run(rt: Runtime, state: dict) -> dict:
    set_task(state["workflow_id"], "report", "running")
    results = state.get("results_override") or state["results"]
    findings = [f for a in ("data_analyst", "research") for f in results.get(a, {}).get("findings", [])]
    recommendations = sorted(results.get("strategy", {}).get("recommendations", []),
                             key=lambda r: PRIORITY[r["priority"]])
    payload = {"objective": state["plan"]["objective"], "findings": findings, "recommendations": recommendations,
               "approver_feedback": state.get("approver_feedback")}
    for _ in range(2):
        out = rt.call(state, "report_generator", ExecutiveSummary, payload, "report")
        bad = unsupported_numbers(" ".join([out.summary, *out.key_points]), allowed_numbers(state))
        if not bad:
            summary, key_points = out.summary, out.key_points
            break
        payload["correction"] = f"Remove these unsupported numbers: {bad}"
    else:
        summary = "The generated summary could not be verified, so the verified findings are listed instead."
        key_points = [f["statement"] for f in findings[:7]]

    analysis, evidence = state.get("analysis") or {}, state["evidence"]
    limits = list(state.get("limitations", [])) + analysis.get("limitations", [])
    limits += [x for a in ("data_analyst", "research") for x in results.get(a, {}).get("limitations", [])]
    cited = {i for f in findings + recommendations for i in f["evidence_ids"]}
    content = {
        "title": state["title"], "objective": state["plan"]["objective"],
        "generated": datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC"),
        "summary": summary, "key_points": key_points, "findings": findings, "recommendations": recommendations,
        "metrics": [{"id": k, "label": e["description"], "value": e["value"], "unit": e["unit"]}
                    for k, e in evidence.items() if e["kind"] == "metric"],
        "tables": analysis.get("tables", []), "charts": analysis.get("charts", []),
        "series": analysis.get("series", []), "limitations": list(dict.fromkeys(limits)),
        "sources": [{"id": k, "source": e["source"]} for k, e in evidence.items() if e["kind"] != "metric" and k in cited]
        + [{"id": "m:*", "source": s} for s in sorted({e["source"] for e in evidence.values() if e["kind"] == "metric"})],
        "review": state.get("review"),
    }
    publish = state["settings"].get("publish", True) or state.get("needs_human", False)
    with new_session() as db:
        wid = state["workflow_id"]
        db.execute(delete(m.Evidence).where(m.Evidence.workflow_id == wid))
        db.add_all(m.Evidence(workflow_id=wid, key=k, kind=e["kind"], description=e["description"],
                              value={"value": e["value"]}, source=e["source"]) for k, e in evidence.items())
        version = (db.scalar(select(func.max(m.Report.version)).where(m.Report.workflow_id == wid)) or 0) + 1
        db.execute(update(m.Report).where(m.Report.workflow_id == wid, m.Report.status != "published")
                   .values(status="superseded"))
        report = m.Report(org_id=state["org_id"], workflow_id=wid, version=version, title=state["title"],
                          content=content, html=to_html(content, draft=True),
                          status="pending_approval" if publish else "draft")
        db.add(report)
        db.commit()
        report_id = report.id
    set_task(state["workflow_id"], "report", "completed")
    return {"report_id": report_id, "needs_approval": publish}
