import hashlib
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.text import clean
from app.database import models as m
from app.policy.guard import find_injection, validate_upload
from app.services.common import audit
from app.tools.analysis import load
from app.tools.documents import extract


def path_for(key: str) -> Path:
    return get_settings().storage_dir / key


def read(document: m.Document) -> bytes:
    return path_for(document.storage_key).read_bytes()


def store(db: Session, user: m.User, filename: str, data: bytes) -> m.Document:
    s = get_settings()
    filename = clean(Path(filename.replace("\\", "/")).name)[-255:]
    kind = validate_upload(filename, data, s.max_upload_mb)
    chunks = extract(kind, data) if kind in {"pdf", "docx", "txt"} else []
    if kind in {"csv", "xlsx"}:
        load(kind, data, s.max_rows)  # reject unreadable datasets at upload time
    flags = sorted({hit for _, text in chunks for hit in find_injection(text)})[:5]
    doc = m.Document(id=m.new_id(), org_id=user.org_id, department_id=user.department_id, user_id=user.id,
                     filename=filename, kind=kind, size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                     storage_key="", flags=flags)
    doc.storage_key = f"{user.org_id}/{doc.id}.{kind}"  # never built from the user's file name
    target = path_for(doc.storage_key)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    db.add(doc)
    db.flush()
    db.add_all(m.DocumentChunk(document_id=doc.id, position=i, location=loc, text=text)
               for i, (loc, text) in enumerate(chunks))
    audit(db, user.org_id, user.id, "document.uploaded", doc.id, kind=kind, size=doc.size)
    if flags:
        audit(db, user.org_id, user.id, "security.suspicious_document", doc.id, matches=flags)
    db.commit()
    return doc


def search_chunks(db: Session, document_ids: list[str], query: str, limit: int = 8) -> list[m.DocumentChunk]:
    """Full-text search within documents the caller has already been authorised for."""
    if not document_ids:
        return []
    words = " or ".join(w for w in query.split() if len(w) > 2)[:400]
    vector = func.to_tsvector("english", m.DocumentChunk.text)
    tsquery = func.websearch_to_tsquery("english", words)
    base = select(m.DocumentChunk).where(m.DocumentChunk.document_id.in_(document_ids))
    hits = list(db.scalars(base.where(vector.op("@@")(tsquery))
                           .order_by(func.ts_rank(vector, tsquery).desc()).limit(limit)))
    if not hits:  # e.g. "summarise this": fall back to the start of each document
        hits = list(db.scalars(base.order_by(m.DocumentChunk.position).limit(limit)))
    return hits
