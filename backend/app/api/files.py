from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user, page, require
from app.api.util import ok, paginate, row
from app.core.config import get_settings
from app.database import models as m
from app.database.db import get_db
from app.policy.guard import FileRejected
from app.services import files
from app.services.common import audit, scoped
from app.tools.analysis import AnalysisError, analyse, load

router = APIRouter(prefix="/files", tags=["data"])


def public(d: m.Document) -> dict:
    return row(d, "storage_key", "sha256")


def owned(db: Session, user: m.User, document_id: str) -> m.Document:
    doc = db.scalars(scoped(select(m.Document).where(m.Document.id == document_id), m.Document, user)).first()
    if not doc:
        raise HTTPException(404, "File not found")
    return doc


@router.post("", status_code=201)
def upload(file: UploadFile, user: m.User = Depends(require("file:upload")), db: Session = Depends(get_db)):
    data = file.file.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
    try:
        return ok(public(files.store(db, user, file.filename or "upload", data)))
    except (FileRejected, AnalysisError) as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        if exc.__class__.__module__.startswith(("pypdf", "docx")):
            raise HTTPException(422, "The document could not be read")
        raise


@router.get("")
def list_files(user: m.User = Depends(current_user), db: Session = Depends(get_db), paging=Depends(page)):
    return paginate(db, scoped(select(m.Document), m.Document, user), m.Document.created_at.desc(), paging, public)


@router.get("/{document_id}/inspect")
def inspect(document_id: str, period: str = "quarter", user: m.User = Depends(current_user),
            db: Session = Depends(get_db)):
    doc = owned(db, user, document_id)
    if doc.kind in {"csv", "xlsx"}:
        try:
            df = load(doc.kind, files.read(doc), get_settings().max_rows)
            result = analyse(df, "month" if period == "month" else "quarter")
        except AnalysisError as exc:
            raise HTTPException(422, str(exc))
        preview = df.head(10).astype(object).where(df.head(10).notna(), None)
        result["preview"] = {"columns": list(df.columns), "rows": [[str(v) if v is not None else None for v in r]
                                                                  for r in preview.values.tolist()]}
        return ok(result)
    chunks = db.scalars(select(m.DocumentChunk).where(m.DocumentChunk.document_id == doc.id)
                        .order_by(m.DocumentChunk.position).limit(10))
    return ok({"chunks": [{"location": c.location, "text": c.text} for c in chunks], "flags": doc.flags})


@router.delete("/{document_id}")
def delete(document_id: str, user: m.User = Depends(current_user), db: Session = Depends(get_db)):
    doc = owned(db, user, document_id)
    if doc.user_id != user.id and "data:org" not in user.permissions:
        raise HTTPException(403, "Only the owner or an administrator can delete this file")
    path = files.path_for(doc.storage_key)
    audit(db, user.org_id, user.id, "document.deleted", doc.id)
    db.delete(doc)
    db.commit()
    path.unlink(missing_ok=True)
    return ok(True)
