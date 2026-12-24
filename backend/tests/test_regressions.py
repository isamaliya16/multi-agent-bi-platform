"""Each test here reproduces a defect found in review."""
import subprocess
import sys

from conftest import BACKEND, add_user, register
from fakes import FakeProvider
from test_tools import CSV
from test_workflow import decide, get, run, submit  # noqa: F401

from app.tools.analysis import analyse, load


def metrics(data: bytes, period="month"):
    r = analyse(load("csv", data, 1000), period)
    return r, {k: v["value"] for k, v in r["metrics"].items()}


def test_us_style_dates_are_read_month_first():
    r, _ = metrics(b"date,revenue\n01/15/2026,10\n02/03/2026,20\n02/28/2026,5\n")
    assert [p["period"] for p in r["series"]] == ["2026-01", "2026-02"]


def test_day_first_dates_stay_day_first():
    r, _ = metrics(b"date,revenue\n15/01/2026,10\n03/02/2026,20\n28/02/2026,5\n")
    assert [p["period"] for p in r["series"]] == ["2026-01", "2026-02"]


def test_ambiguous_dates_are_disclosed():
    r, _ = metrics(b"date,revenue\n01/02/2026,10\n03/04/2026,20\n")
    assert any("day/month" in x for x in r["limitations"])


def test_decimal_comma_numbers():
    _, m = metrics(b"date;revenue\n2026-01-01;1.234,50\n2026-01-02;2.000,25\n")
    assert m["revenue.total"] == 3234.75


def test_revenue_column_wins_over_other_amounts():
    _, m = metrics(b"date,discount_amount,total_units,revenue\n2026-01-01,5,3,100\n2026-01-02,6,4,200\n")
    assert m["revenue.total"] == 300


def test_control_characters_do_not_break_upload_or_export(client, run):
    admin = register(client)
    r = client.post("/api/files", headers=admin, files={"file": ("n.txt", b"Supply\x0b was\x01 short.\nMore text")})
    assert r.status_code == 201, r.text
    data = CSV.replace(b"North", b"No\x01rth")
    wid = submit(client, admin, files=(("s.csv", data),), publish=False)
    run()
    report = get(client, admin, wid)["reports"][0]["id"]
    for fmt in ("html", "pdf", "docx"):
        assert client.get(f"/api/reports/{report}/export?format={fmt}", headers=admin).status_code == 200, fmt
    r = client.post("/api/workflows", headers=admin, json={"title": "bad\x00title", "request": "why did sales\x00 fall?"})
    assert r.status_code == 201, r.text


def test_old_versions_are_not_left_waiting_for_approval(client, run):
    admin = register(client)
    wid = submit(client, admin)
    run()
    decide(client, admin, wid, "modify", "Shorter")
    run()
    assert [r["status"] for r in get(client, admin, wid)["reports"]] == ["superseded", "pending_approval"]
    client.post(f"/api/workflows/{wid}/cancel", headers=admin)
    assert [r["status"] for r in get(client, admin, wid)["reports"]] == ["superseded", "cancelled"]


def test_dates_in_prose_are_not_treated_as_invented_numbers(client, run):
    admin = register(client)
    wid = submit(client, admin, publish=False)
    fake = FakeProvider(data_analyst=lambda d: {"summary": "Sales fell between 31 March and 30 June.", "findings": [
        {"statement": "The quarter ending 30th June was weaker than the one ending March 31.",
         "evidence_ids": ["m:revenue.change_pct"]}]})
    run(fake)
    assert fake.calls.count("data_analyst") == 1 and get(client, admin, wid)["status"] == "completed"


def test_manager_approves_own_department_only(client, run):
    admin = register(client)
    emp = add_user(client, admin, "e@acme.test", "employee", "Sales")
    other = add_user(client, admin, "o@acme.test", "manager", "Finance")
    boss = add_user(client, admin, "b@acme.test", "manager", "Sales")
    wid = submit(client, emp)
    run()
    assert decide(client, other, wid, "approve").status_code == 404
    assert decide(client, boss, wid, "approve").status_code == 200


def test_abandoned_evaluations_are_closed_on_restart(client, db):
    from app.database import models as m
    from app.main import create_app
    from fastapi.testclient import TestClient
    register(client)
    org = db.query(m.Organization).one()
    run_ = m.EvaluationRun(org_id=org.id, agent="security", dataset_version="x", status="running")
    db.add(run_)
    db.commit()
    with TestClient(create_app()):
        pass
    db.refresh(run_)
    assert run_.status == "failed"


def test_duplicate_insert_race_is_a_conflict_not_a_crash(client, monkeypatch):
    from app.api import auth
    register(client)
    monkeypatch.setattr(auth, "_ensure_free", lambda *a: None)  # simulates two requests passing the check together
    r = client.post("/api/auth/register",
                    json={"organization": "Again", "email": "admin@acme.test", "password": "long-enough-pw"})
    assert r.status_code == 409


def test_migration_can_be_reversed_and_reapplied():
    for args in (["downgrade", "base"], ["upgrade", "head"]):
        r = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-800:]
