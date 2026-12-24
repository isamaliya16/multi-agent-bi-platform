"""Reference data, audit logging and the single place where row-level access is decided."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import models as m

ROLE_PERMISSIONS = {
    "employee": {"workflow:create", "file:upload"},
    "manager": {"workflow:create", "file:upload", "report:approve", "data:department", "audit:read"},
    "admin": {"workflow:create", "file:upload", "report:approve", "data:org", "audit:read",
              "user:manage", "prompt:manage", "eval:run"},
}

AGENTS = {
    "orchestrator": ("Manager / Orchestrator", ["Classify intent", "Plan tasks", "Route, retry and enforce limits"]),
    "research": ("Business Research", ["Search authorised sources", "Summarise with references"]),
    "data_analyst": ("Data Analyst", ["Profile datasets", "Calculate KPIs in code", "Explain findings"]),
    "strategy": ("Business Strategy", ["Recommend and prioritise actions with evidence"]),
    "reviewer": ("Quality Reviewer", ["Check evidence, numbers and completeness"]),
    "report_generator": ("Report Generator", ["Write the executive summary", "Assemble the report"]),
    "security": ("Compliance and Security", ["Detect injection", "Mask sensitive data", "Flag risky requests"]),
}


def seed_reference_data(db: Session) -> None:
    perms = {p.code: p for p in db.scalars(select(m.Permission))}
    for code in set().union(*ROLE_PERMISSIONS.values()) - perms.keys():
        perms[code] = m.Permission(code=code)
        db.add(perms[code])
    roles = {r.name: r for r in db.scalars(select(m.Role))}
    for name, codes in ROLE_PERMISSIONS.items():
        role = roles.get(name) or m.Role(name=name)
        role.permissions = [perms[c] for c in sorted(codes)]
        db.add(role)
    known = set(db.scalars(select(m.Agent.name)))
    for name, (role, duties) in AGENTS.items():
        if name not in known:
            db.add(m.Agent(name=name, role=role, responsibilities=duties))
    db.commit()


def audit(db: Session, org_id: str, actor_id: str | None, action: str, target: str = "", **detail) -> None:
    db.add(m.AuditLog(org_id=org_id, actor_id=actor_id, action=action, target=target, detail=detail))


def scoped(query, model, user: m.User):
    """Admins see the organisation, managers their department and own rows, others only their own."""
    query = query.where(model.org_id == user.org_id)
    if "data:org" in user.permissions:
        return query
    own = model.user_id == user.id
    if "data:department" in user.permissions and user.department_id:
        return query.where(own | (model.department_id == user.department_id))
    return query.where(own)
