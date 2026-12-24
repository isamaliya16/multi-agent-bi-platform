import io

from docx import Document as Docx
from pypdf import PdfReader

from app.core.text import clean

CHUNK = 1500
MAX_CHARS = 2_000_000


def extract(kind: str, data: bytes) -> list[tuple[str, str]]:
    """Return (location, text) pairs so that every quote can be traced to a page or paragraph."""
    if kind == "pdf":
        parts = [(f"page {i}", p.extract_text() or "") for i, p in enumerate(PdfReader(io.BytesIO(data)).pages, 1)]
    elif kind == "docx":
        doc = Docx(io.BytesIO(data))
        parts = [(f"paragraph {i}", p.text) for i, p in enumerate(doc.paragraphs, 1)]
        parts += [(f"table {t}", "\n".join(" | ".join(c.text for c in r.cells) for r in table.rows))
                  for t, table in enumerate(doc.tables, 1)]
    elif kind == "txt":
        parts = [(f"line {i}", line) for i, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1)]
    else:
        return []
    chunks, size, buf, first = [], 0, [], None
    total = 0
    for location, text in parts:
        text = clean(text).strip()
        total += len(text)
        if total > MAX_CHARS:
            break
        while text:
            piece, text = text[:CHUNK], text[CHUNK:]
            if buf and size + len(piece) > CHUNK:
                chunks.append((first, "\n".join(buf)))
                buf, size = [], 0
            if not buf:
                first = location
            buf.append(piece)
            size += len(piece)
    if buf:
        chunks.append((first, "\n".join(buf)))
    return chunks
