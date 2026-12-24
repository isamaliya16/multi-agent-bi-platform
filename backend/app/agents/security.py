from app.agents.base import Runtime
from app.database.db import new_session
from app.policy.guard import find_forbidden, find_injection
from app.schemas.agent import SecurityOpinion
from app.services.common import audit


def run(rt: Runtime, state: dict) -> dict:
    hits = find_injection(state["request"]) + find_forbidden(state["request"])
    if hits:
        _log(state, "security.blocked_request", matches=hits)
        return {"blocked": "The request asks for something this system does not allow."}
    opinion = rt.call(state, "security", SecurityOpinion, {"request": state["request"]}, "security")
    if opinion.suspicious:  # a model opinion alone never blocks; it sends the result to a person
        _log(state, "security.flagged_request", reason=opinion.reason[:300])
        return {"needs_human": True, "limitations": ["The request was flagged for human review by the security check."]}
    return {}


def _log(state, action, **detail):
    with new_session() as db:
        audit(db, state["org_id"], state["user_id"], action, state["workflow_id"], **detail)
        db.commit()
