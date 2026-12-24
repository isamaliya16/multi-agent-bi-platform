"""Deterministic checks first; the model judges only what code cannot."""
import json
import re

from app.agents.base import Runtime, set_task
from app.core.config import get_settings
from app.schemas.agent import Review

NUMBER = re.compile(r"(?<![A-Za-z_])\d+(?:,\d{2,3})*(?:\.\d+)?")


MONTH = (r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
         r"|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b")
# "31 March", "30th June", "March 31": calendar dates, not claims about the business
CALENDAR = re.compile(rf"\b(?:[12]?\d|3[01])(?:st|nd|rd|th)?\s+{MONTH}|\b{MONTH}\s+(?:[12]?\d|3[01])(?:st|nd|rd|th)?(?![\d%]|[.,]\d)")


def numbers(text: str) -> set[float]:
    return {float(x.replace(",", "")) for x in NUMBER.findall(text)}


def allowed_numbers(state: dict, ids: list[str] | None = None) -> set[float]:
    """Numbers a statement may use: computed metrics, table cells, cited source text and the request."""
    allowed = set(range(0, 13)) | numbers(state["request"])
    for key, e in state["evidence"].items():
        if e["kind"] == "metric":
            v = abs(e["value"])
            allowed |= {v, round(v), round(v, 1)} | numbers(e["description"])
        elif ids is None or key in ids:
            allowed |= numbers(e.get("text", ""))
    analysis = state.get("analysis") or {}
    for table in analysis.get("tables", []):
        for r in table["rows"]:
            for cell in r:
                if isinstance(cell, (int, float)):
                    allowed |= {abs(cell), round(abs(cell)), round(abs(cell), 1)}
                elif cell is not None:
                    allowed |= numbers(str(cell))
    allowed |= numbers(json.dumps(analysis.get("compared") or {}))
    return allowed


def unsupported_numbers(text: str, allowed: set[float]) -> list[float]:
    return sorted(n for n in numbers(CALENDAR.sub(" ", text)) if n not in allowed)


def check_item(state: dict, text: str, ids: list[str]) -> str | None:
    missing = [i for i in ids if i not in state["evidence"]]
    if missing:
        return f"cites evidence that does not exist: {missing}"
    bad = unsupported_numbers(text, allowed_numbers(state, ids))
    if bad:
        return f"uses numbers not found in the evidence: {bad}"
    return None


def items(state: dict):
    for agent in ("data_analyst", "research"):
        for i, f in enumerate(state["results"].get(agent, {}).get("findings", [])):
            yield agent, "findings", i, f["statement"], f["evidence_ids"]
    for i, r in enumerate(state["results"].get("strategy", {}).get("recommendations", [])):
        text = " ".join(r[k] for k in ("problem", "solution", "expected_impact", "risks"))
        yield "strategy", "recommendations", i, text, r["evidence_ids"]


def deterministic(state: dict) -> list[dict]:
    issues = []
    for agent, _, i, text, ids in items(state):
        problem = check_item(state, text, ids)
        if not problem and agent == "strategy" and re.search(r"\bguarantee", text, re.I):
            problem = "promises a guaranteed result"
        if problem:
            issues.append({"agent": agent, "index": i, "problem": f"item {i + 1} {problem}"})
    for agent in ("data_analyst", "research"):
        r = state["results"].get(agent)
        if r and (problem := unsupported_numbers(r["summary"], allowed_numbers(state))):
            issues.append({"agent": agent, "index": None, "problem": f"summary uses unsupported numbers: {problem}"})
    return issues


def run(rt: Runtime, state: dict) -> dict:
    set_task(state["workflow_id"], "review", "running")
    issues = deterministic(state)
    if not issues:
        verdict = rt.call(state, "reviewer", Review, {
            "objective": state["plan"]["objective"],
            "results": state["results"],
            "evidence": {k: [v["description"][:300], v["value"]] for k, v in state["evidence"].items()}}, "review")
        if not verdict.passed:
            issues = [{"agent": i.agent, "index": None, "problem": i.problem} for i in verdict.issues
                      if i.agent in state["results"]]
            if not issues:
                issues = [{"agent": None, "index": None, "problem": "The reviewer did not pass the result."}]
    attempts = dict(state.get("attempts", {}))
    retry = sorted({i["agent"] for i in issues if i["agent"]})
    if retry and all(attempts.get(a, 0) < get_settings().max_task_retries for a in retry):
        for a in retry:
            attempts[a] = attempts.get(a, 0) + 1
        set_task(state["workflow_id"], "review", "pending")
        return {"retry": retry, "attempts": attempts,
                "feedback": {a: "; ".join(i["problem"] for i in issues if i["agent"] == a) for a in retry}}
    set_task(state["workflow_id"], "review", "completed")
    if not issues:
        return {"retry": [], "review": {"passed": True, "removed": 0, "unresolved": []}}
    # Retries are used up: drop provably wrong items, disclose the rest, and require a person.
    results = json.loads(json.dumps(state["results"]))
    removed = 0
    for agent, field, index in sorted({(i["agent"], "recommendations" if i["agent"] == "strategy" else "findings",
                                        i["index"]) for i in issues if i["index"] is not None},
                                      key=lambda x: -x[2]):
        del results[agent][field][index]
        removed += 1
    for i in issues:
        if i["index"] is None and i["agent"] in results and i["problem"].startswith("summary"):
            results[i["agent"]]["summary"] = "Summary withheld because it could not be verified."
    unresolved = [i["problem"] for i in issues]
    return {"retry": [], "results_override": results, "needs_human": True,
            "review": {"passed": False, "removed": removed, "unresolved": unresolved},
            "limitations": [f"Quality review was not fully passed: {p}" for p in unresolved[:6]]}
