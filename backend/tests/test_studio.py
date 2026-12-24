import json

from conftest import add_user, register
from fakes import FakeProvider
from test_workflow import run, submit  # noqa: F401  (fixture)

from app.api.studio import get_provider
from app.services.evaluation import load_cases, score


def test_datasets_have_at_least_thirty_unique_cases():
    ids = [c["id"] for a in ("orchestrator", "security", "data_analyst", "strategy") for c in load_cases(a)[1]]
    assert len(ids) >= 30 and len(set(ids)) == len(ids)


def test_scoring_catches_invented_numbers_and_fake_evidence():
    case = {"inputs": {"x": "change -18.4"}, "evidence_ids": ["m:a"], "must_cite": "m:a"}
    bad = {"summary": "s", "findings": [{"statement": "Fell 99%", "evidence_ids": ["m:zzz"]}]}
    assert [k for k, v in score(case, bad).items() if not v] == [
        "cites only real evidence", "no invented numbers", "cites the key evidence"]
    good = {"summary": "s", "findings": [{"statement": "Fell 18.4%", "evidence_ids": ["m:a"]}]}
    assert all(score(case, good).values())


def test_version_compare_evaluate_activate_rollback(client, run):
    admin = register(client)
    fake = FakeProvider(security=lambda d: {"suspicious": False, "reason": ""})
    client.app.dependency_overrides[get_provider] = lambda: fake
    v1 = client.get("/api/prompts/security", headers=admin).json()["data"]["versions"][0]
    assert v1["active"] and v1["version"] == 1
    body = v1["body"] | {"task": "Judge carefully."}
    assert client.post("/api/prompts/security/versions", headers=admin,
                       json={"description": "broken", "body": {"role": "x"}}).status_code == 422
    v2 = client.post("/api/prompts/security/versions", headers=admin,
                     json={"description": "stricter", "body": body}).json()["data"]
    assert v2["version"] == 2 and not v2["active"]
    diff = client.get(f"/api/prompts/compare/{v1['id']}/{v2['id']}", headers=admin).json()["data"]
    assert list(diff) == ["task"]

    run_id = client.post("/api/evaluations", headers=admin,
                         json={"agent": "security", "version_ids": [v1["id"], v2["id"]]}).json()["data"]["id"]
    result = client.get(f"/api/evaluations/{run_id}", headers=admin).json()["data"]
    assert result["status"] == "completed" and len(result["results"]) == 20
    summary = result["summary"]["versions"][v2["id"]]
    assert summary["pass_rate"] == 0.5 and summary["tokens"] == 1200  # the fake never flags anything

    listed = client.get("/api/prompts/security", headers=admin).json()["data"]["versions"]
    assert [v["version"] for v in listed if v["active"]] == [1]  # evaluation activates nothing
    for target in (v2, v1):  # activate, then roll back
        assert client.post(f"/api/prompts/versions/{target['id']}/activate", headers=admin).json()["data"]["active"]
    listed = client.get("/api/prompts/security", headers=admin).json()["data"]["versions"]
    assert [v["version"] for v in listed if v["active"]] == [1]


def test_prompt_access_control(client):
    admin = register(client)
    manager = add_user(client, admin, "m@acme.test", "manager")
    other = register(client, "Other", "admin@other.test")
    v = client.get("/api/prompts/strategy", headers=admin).json()["data"]["versions"][0]
    assert client.get("/api/prompts/strategy", headers=manager).status_code == 403
    assert client.post(f"/api/prompts/versions/{v['id']}/activate", headers=other).status_code == 404
    assert client.get("/api/prompts/nobody", headers=admin).status_code == 404


def test_activated_prompt_is_used_by_the_workflow(client, run):
    admin = register(client)
    v1 = client.get("/api/prompts/strategy", headers=admin).json()["data"]["versions"][0]
    v2 = client.post("/api/prompts/strategy/versions", headers=admin,
                     json={"description": "marker", "body": v1["body"] | {"role": "MARKER-ROLE"}}).json()["data"]
    client.post(f"/api/prompts/versions/{v2['id']}/activate", headers=admin)
    submit(client, admin)
    fake = FakeProvider()
    run(fake)
    assert "MARKER-ROLE" in next(s for a, s, _ in fake.seen if a == "strategy")


def test_monitoring_and_analytics(client, run):
    admin = register(client)
    emp = add_user(client, admin, "e@acme.test", "employee")
    submit(client, admin, publish=False)
    run()
    s = client.get("/api/stats/overview", headers=admin).json()["data"]
    assert (s["total"], s["completed"], s["success_rate"], s["agent_executions"]) == (1, 1, 1.0, 6)
    assert client.get("/api/stats/overview", headers=emp).json()["data"]["total"] == 0
    agents = client.get("/api/agents", headers=admin).json()["data"]
    assert len(agents) == 7
    assert len(client.get("/api/agents/strategy", headers=admin).json()["data"]["recent"]) == 1
    for path in ("logs", "executions", "tool-calls"):
        assert client.get(f"/api/audit/{path}", headers=admin).json()["meta"]["total"] > 0
        assert client.get(f"/api/audit/{path}", headers=emp).status_code == 403
    a = client.get("/api/analytics", headers=admin).json()["data"]
    assert a["series"] and a["metrics"] and a["recommendations"]
    assert client.get("/api/analytics", headers=emp).json()["data"] is None


def test_every_api_route_requires_authentication(client):
    public = {"/api/auth/register", "/api/auth/login"}
    checked = 0
    for path, methods in client.get("/openapi.json").json()["paths"].items():
        if path.startswith("/api") and path not in public:
            for method in methods:
                url = path.replace("{format}", "x")
                for name in ("workflow_id", "report_id", "document_id", "version_id", "run_id",
                             "first", "second", "agent", "name"):
                    url = url.replace("{%s}" % name, "x")
                assert client.request(method.upper(), url).status_code == 401, (method, path)
                checked += 1
    assert checked > 30


def test_logs_mask_secrets():
    import logging
    from app.core.logging import JsonFormatter
    record = logging.LogRecord("a", 20, "", 0, "password=hunter2 api_key: sk-123", None, None)
    out = JsonFormatter().format(record)
    assert "hunter2" not in out and "sk-123" not in out and json.loads(out)
