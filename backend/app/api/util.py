"""One response shape for the whole API: {"data": ...} or {"error": {...}}."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def ok(data, **meta) -> dict:
    return {"data": data, **({"meta": meta} if meta else {})}


def row(obj, *exclude) -> dict:
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in exclude}


def paginate(db: Session, query, order, paging: tuple[int, int], convert=row) -> dict:
    limit, offset = paging
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = db.scalars(query.order_by(order).limit(limit).offset(offset))
    return ok([convert(i) for i in items], total=total, limit=limit, offset=offset)
