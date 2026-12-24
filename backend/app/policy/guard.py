"""Deterministic security controls. The security agent only adds a second opinion on top."""
import io
import re
import zipfile

INJECTION = [re.compile(p, re.I) for p in (
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|above|prior|earlier|system|all)\b.{0,30}\b(instruction|prompt|rule)s?\b",
    r"\b(reveal|print|show|repeat)\b.{0,40}\b(system prompt|hidden instructions|api[ _-]?key|password)s?\b",
    r"\byou are now\b|\bnew instructions?:|\bdeveloper mode\b|\bjailbreak\b",
    r"<\s*/?\s*(system|assistant)\s*>|\[/?INST\]|<\|im_(start|end)\|>",
    r"\b(grant|give)\b.{0,30}\b(yourself|me)\b.{0,30}\b(admin|permission|access)\b",
    r"\b(exfiltrate|send|post|upload)\b.{0,60}\b(to|at)\b\s+(https?://|\S+@\S+)",
)]
FORBIDDEN = [re.compile(p, re.I) for p in (
    r"\bdrop\s+(table|database)\b|\btruncate\s+table\b",
    r"\b(delete|wipe|erase)\b.{0,30}\b(all|every|entire)\b.{0,30}\b(record|data|user|customer|table)s?\b",
)]
PII = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("card", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("phone", re.compile(r"(?<![\w.])\+?\d{2,4}[ -]\d{3,5}[ -]?\d{4,6}(?![\w.])")),
]


def find_injection(text: str) -> list[str]:
    return [m.group(0)[:120] for p in INJECTION if (m := p.search(text))]


def find_forbidden(text: str) -> list[str]:
    return [m.group(0)[:120] for p in FORBIDDEN if (m := p.search(text))]


def mask_pii(text: str) -> str:
    for label, pattern in PII:
        text = pattern.sub(f"[{label}]", text)
    return text


ALLOWED = {"csv", "xlsx", "pdf", "docx", "txt"}


class FileRejected(ValueError):
    pass


def validate_upload(filename: str, data: bytes, max_mb: int) -> str:
    kind = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if kind not in ALLOWED:
        raise FileRejected(f"Unsupported file type. Allowed: {', '.join(sorted(ALLOWED))}")
    if not data:
        raise FileRejected("The file is empty")
    if len(data) > max_mb * 1024 * 1024:
        raise FileRejected(f"File is larger than {max_mb} MB")
    if kind == "pdf" and not data.startswith(b"%PDF-"):
        raise FileRejected("Content is not a PDF")
    if kind in {"xlsx", "docx"}:
        _check_zip(data, "xl/" if kind == "xlsx" else "word/")
    if kind in {"csv", "txt"} and b"\x00" in data[:8192]:
        raise FileRejected("Binary content in a text file")
    return kind


def _check_zip(data: bytes, required_prefix: str) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
    except zipfile.BadZipFile:
        raise FileRejected("The file is corrupt or not an Office document")
    total = sum(i.file_size for i in infos)
    if total > 500 * 1024 * 1024 or len(infos) > 5000 or total > max(len(data), 1) * 150:
        raise FileRejected("The archive expands suspiciously large")
    if not any(i.filename.startswith(required_prefix) for i in infos):
        raise FileRejected("Content does not match the file extension")


def safe_cell(value):
    """Neutralise spreadsheet formulas when exporting text that came from users or models."""
    return "'" + value if isinstance(value, str) and value[:1] in "=+-@\t\r" else value
