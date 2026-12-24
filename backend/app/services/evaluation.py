"""Runs fixed scenarios against prompt versions and scores them with deterministic checks.

These checks measure intent, structure, evidence use and invented numbers. They do not measure
writing quality; review outputs by hand for that."""
import hashlib
import json
import logging
import time

import yaml

from app.agents.reviewer import numbers, unsupported_numbers
from app.core.config import get_settings
from app.database import models as m
from app.database.db import new_session
from app.llm.provider import LLMError, Provider, Usage, structured
from app.prompting.registry import render, untrusted
from app.schemas.agent import Narrative, PlanDraft, SecurityOpinion, Strategy

log = logging.getLogger("evaluation")
OUTPUTS = {"orchestrator": PlanDraft, "security": SecurityOpinion, "data_analyst": Narrative, "strategy": Strategy}


def dataset_path(agent: str):
    return get_settings().prompts_dir.parent / "evaluation" / "datasets" / f"{agent}.yaml"


def load_cases(agent: str) -> tuple[str, list[dict]]:
    text = dataset_path(agent).read_text()
    return hashlib.sha256(text.encode()).hexdigest()[:12], yaml.safe_load(text)


def score(case: dict, output: dict) -> dict:
    """Return {check name: passed}."""
    checks = {f"{k} is {v}": output.get(k) == v for k, v in case.get("expect", {}).items()}
    items = output.get("findings", []) + output.get("recommendations", [])
    if items:
        valid = set(case.get("evidence_ids", []))
        checks["cites only real evidence"] = all(set(i["evidence_ids"]) <= valid for i in items)
        allowed = numbers(json.dumps(case["inputs"])) | set(range(0, 13))
        text = " ".join(str(v) for i in items for k, v in i.items() if k != "evidence_ids")
        checks["no invented numbers"] = not unsupported_numbers(f"{text} {output.get('summary', '')}", allowed)
        checks["no guarantees"] = "guarantee" not in text.lower()
    if case.get("must_cite"):
        checks["cites the key evidence"] = any(case["must_cite"] in i["evidence_ids"] for i in items)
    return checks


def run_case(provider: Provider, body: dict, agent: str, case: dict) -> dict:
    usage, started = Usage(), time.monotonic()
    result = {"output": None, "error": None}
    try:
        user = "\n\n".join(untrusted(k, v) for k, v in case["inputs"].items())
        result["output"] = structured(provider, render(body), user, OUTPUTS[agent], usage).model_dump()
        result["checks"] = score(case, result["output"])
    except LLMError as exc:
        result["error"], result["checks"] = str(exc), {"valid output": False}
    values = list(result["checks"].values())
    result.update(score=sum(values) / len(values) if values else 1.0, passed=all(values),
                  latency_ms=int((time.monotonic() - started) * 1000),
                  input_tokens=usage.input_tokens, output_tokens=usage.output_tokens)
    return result


def summarise(rows: list[dict]) -> dict:
    n = len(rows)
    by_case: dict[str, set] = {}
    for r in rows:
        by_case.setdefault(r["case_id"], set()).add(r["passed"])
    return {"runs": n, "pass_rate": round(sum(r["passed"] for r in rows) / n, 3),
            "quality_score": round(sum(r["score"] for r in rows) / n, 3),
            "consistency": round(sum(len(v) == 1 for v in by_case.values()) / len(by_case), 3),
            "failure_rate": round(sum(bool(r["error"]) for r in rows) / n, 3),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / n),
            "tokens": sum(r["input_tokens"] + r["output_tokens"] for r in rows),
            "failed_cases": sorted({r["case_id"] for r in rows if not r["passed"]})}


def execute(run_id: str, provider: Provider, repeats: int) -> None:
    with new_session() as db:
        run = db.get(m.EvaluationRun, run_id)
        try:
            _, cases = load_cases(run.agent)
            summary = {}
            for version_id in run.prompt_version_ids:
                version = db.get(m.PromptVersion, version_id)
                rows = []
                for case in cases:
                    for _ in range(repeats):
                        r = run_case(provider, version.body, run.agent, case) | {"case_id": case["id"]}
                        rows.append(r)
                        db.add(m.EvaluationResult(run_id=run.id, prompt_version_id=version_id, **r))
                        db.commit()
                summary[version_id] = summarise(rows) | {"version": version.version}
            run.summary, run.status = {"model": provider.model, "repeats": repeats, "versions": summary}, "completed"
        except Exception as exc:
            log.error("evaluation failed", exc_info=exc)
            db.rollback()
            run.status, run.summary = "failed", {"error": type(exc).__name__}
        db.commit()
