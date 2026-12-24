"""Reads uploaded documents and, when allowed, searches authorised web sources."""
from sqlalchemy import select

from app.agents.base import Runtime, Stop, log_tool, set_task
from app.database import models as m
from app.database.db import new_session
from app.policy.guard import mask_pii
from app.schemas.agent import Narrative
from app.services.files import search_chunks
from app.tools import search


def run(rt: Runtime, state: dict) -> dict:
    set_task(state["workflow_id"], "research", "running")
    evidence, excerpts, limits = {}, [], []
    if state.get("text_ids"):
        with new_session() as db:
            chunks = search_chunks(db, state["text_ids"], state["plan"]["objective"], 10)
            names = dict(db.execute(select(m.Document.id, m.Document.filename)
                                    .where(m.Document.id.in_(state["text_ids"]))).all())
        for i, c in enumerate(chunks, 1):
            source = f"{names[c.document_id]}, {c.location}"
            evidence[f"d{i}"] = {"kind": "document", "description": c.text[:300], "value": None,
                                 "source": source, "text": c.text}
            excerpts.append({"id": f"d{i}", "source": source, "text": c.text})
        log_tool(state, "research", "search_documents", {"files": state["text_ids"]}, "ok")
    if state["plan"]["needs_research"]:
        queries = state["plan"]["research_queries"] or [state["plan"]["objective"][:200]]
        n = 0
        for query in queries:
            query = mask_pii(query)
            try:
                hits = search.search(query)
                log_tool(state, "research", "web_search", {"query": query}, "ok", f"{len(hits)} results")
            except search.SearchUnavailable as exc:
                log_tool(state, "research", "web_search", {"query": query}, "failed", str(exc))
                limits.append(f"Web search failed for one query: {exc}")
                continue
            for hit in hits:
                if any(e["source"] == hit["url"] for e in evidence.values()):
                    continue
                n += 1
                evidence[f"w{n}"] = {"kind": "web", "description": hit["title"], "value": None,
                                     "source": hit["url"], "text": hit["text"]}
                excerpts.append({"id": f"w{n}", "source": hit["url"], "text": hit["text"]})
    if not excerpts:
        set_task(state["workflow_id"], "research", "failed")
        if not state["plan"]["needs_data"]:
            raise Stop("No readable text or search results were found to work from")
        return {"limitations": limits + ["No document or web evidence could be retrieved."]}
    narrative = rt.call(state, "research", Narrative, {
        "objective": state["plan"]["objective"], "excerpts": excerpts,
        "reviewer_feedback": state.get("feedback", {}).get("research")}, "research")
    set_task(state["workflow_id"], "research", "completed")
    return {"results": {"research": narrative.model_dump()}, "evidence": evidence, "limitations": limits}
