"""Claims queued jobs from PostgreSQL and runs them. Start with: python -m app.worker"""
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.errors import GraphRecursionError
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from sqlalchemy import select, update

from app.agents.base import Runtime, Stop
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.database import models as m
from app.database.db import new_session
from app.llm.provider import Provider, default_provider
from app.services.common import audit
from app.workflows.graph import build

log = logging.getLogger("worker")
HEARTBEAT, STALE = 5, 60


def utcnow():
    return datetime.now(timezone.utc)


class Worker:
    def __init__(self, provider: Provider | None = None):
        url = get_settings().database_url.replace("+psycopg", "")
        self.pool = ConnectionPool(url, kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
                                   min_size=1, max_size=4, open=True)
        saver = PostgresSaver(self.pool)
        saver.setup()
        self.graph = build(Runtime(provider or default_provider()), saver)

    def close(self):
        self.pool.close()

    def claim(self) -> str | None:
        with new_session() as db:
            # a worker that died leaves its job 'running' with no heartbeat: take it back
            db.execute(update(m.Job).where(m.Job.status == "running",
                                           m.Job.locked_at < utcnow() - timedelta(seconds=STALE)).values(status="queued"))
            job = db.scalars(select(m.Job).where(m.Job.status == "queued").order_by(m.Job.created_at)
                             .limit(1).with_for_update(skip_locked=True)).first()
            if not job:
                db.commit()
                return None
            job.status, job.locked_at, job.attempts = "running", utcnow(), job.attempts + 1
            if job.attempts > 3:
                job.status, job.error = "failed", "Gave up after repeated worker crashes"
                w = db.get(m.Workflow, job.workflow_id)
                w.status, w.error = "failed", job.error
                db.commit()
                return None
            db.commit()
            return job.id

    def run_once(self) -> bool:
        job_id = self.claim()
        if not job_id:
            return False
        stop = threading.Event()

        def beat():
            while not stop.wait(HEARTBEAT):
                with new_session() as db:
                    db.execute(update(m.Job).where(m.Job.id == job_id).values(locked_at=utcnow()))
                    db.commit()

        thread = threading.Thread(target=beat, daemon=True)
        thread.start()
        try:
            self.execute(job_id)
        finally:
            stop.set()
            thread.join()
        return True

    def execute(self, job_id: str) -> None:
        s = get_settings()
        with new_session() as db:
            job = db.get(m.Job, job_id)
            w = db.get(m.Workflow, job.workflow_id)
            if w.status == "cancelled":
                job.status = "done"
                db.commit()
                return
            w.status, w.error = "running", None
            w.started_at = w.started_at or utcnow()
            db.commit()
        config = {"configurable": {"thread_id": w.id}, "recursion_limit": s.max_graph_steps}
        status, error = "completed", None
        deadline = time.monotonic() + s.workflow_timeout_s
        try:
            snapshot = self.graph.get_state(config)
            if not snapshot.values:
                stream_input = {"workflow_id": w.id, "org_id": w.org_id, "user_id": w.user_id, "title": w.title,
                                "request": w.request, "settings": w.settings}
            elif job.kind == "resume" and "approval" in snapshot.next:
                stream_input = Command(resume=job.payload)
            else:
                stream_input = None  # continue from the last checkpoint
            for _ in self.graph.stream(stream_input, config):
                if time.monotonic() > deadline:
                    raise Stop("The workflow exceeded its time limit")
            snapshot = self.graph.get_state(config)
            values = snapshot.values
            if "approval" in snapshot.next:
                status = "awaiting_approval"
            elif values.get("blocked"):
                status, error = "blocked", values["blocked"]
            elif values.get("needs_approval") and values.get("decision", {}).get("action") != "approve":
                status = "rejected"
        except Stop as exc:
            status, error = exc.status, str(exc)
        except GraphRecursionError:
            status, error = "failed", "The workflow reached its step limit"
        except Exception as exc:  # recorded, never swallowed silently
            log.error("workflow crashed", exc_info=exc, extra={"workflow_id": w.id})
            status, error = "failed", f"Internal error ({type(exc).__name__})"
        with new_session() as db:
            current = db.get(m.Workflow, w.id, with_for_update=True)
            if current.status != "cancelled":
                current.status, current.error = status, error
                if status != "awaiting_approval":
                    current.finished_at = utcnow()
            db.execute(update(m.Job).where(m.Job.id == job_id).values(status="done", error=error))
            if status in {"failed", "blocked"}:
                db.execute(update(m.WorkflowTask).where(m.WorkflowTask.workflow_id == w.id,
                                                        m.WorkflowTask.status == "running").values(status="failed"))
            audit(db, w.org_id, w.user_id, f"workflow.{current.status}", w.id)
            db.commit()
        log.info("job finished", extra={"workflow_id": w.id, "status": status})


def main():
    setup_logging()
    worker = Worker()
    log.info("worker started")
    while True:
        try:
            if not worker.run_once():
                time.sleep(1)
        except Exception:
            log.exception("worker loop error")
            time.sleep(5)


if __name__ == "__main__":
    main()
