from app.agents.base import Runtime, set_task
from app.schemas.agent import Strategy


def run(rt: Runtime, state: dict) -> dict:
    if not state["plan"]["needs_strategy"]:
        return {}
    set_task(state["workflow_id"], "strategy", "running")
    out = rt.call(state, "strategy", Strategy, {
        "objective": state["plan"]["objective"],
        "findings": [f for r in ("data_analyst", "research") for f in state["results"].get(r, {}).get("findings", [])],
        "valid_evidence": {k: [v["description"][:200], v["value"]] for k, v in state["evidence"].items()},
        "reviewer_feedback": state.get("feedback", {}).get("strategy")}, "strategy")
    set_task(state["workflow_id"], "strategy", "completed")
    return {"results": {"strategy": out.model_dump()}}
