# Architecture

    web pages (app/web) -> REST API (auth, validation) -> jobs table -> worker (LangGraph) -> agents
                                  |                                   |
                             PostgreSQL <------- records, checkpoints |-> model server, search API

Layers depend downward: `api` -> `services` -> `workflows` -> `agents` -> `tools`, `llm`.

Graph: security -> plan -> analyse and research (parallel) -> strategy -> review -> report -> approval -> publish or reject.
Review can send work back to an agent at most `MAX_TASK_RETRIES` times.

Deliberate differences from the Phase 1 design:
- DuckDB is not used; pandas covers the analysis.
- The data analyst runs a fixed analysis suite; the model only explains the results.
- The dashboard is server-rendered in Python (FastAPI, Jinja2, HTMX, Plotly).
- The dashboard uses one plain CSS file, not Tailwind.
- The dashboard polls for status; it does not stream.

## Dashboard
`app/web` holds the pages. Each page calls the application's own REST API in-process, so permissions,
validation, rate limits and audit records are implemented once. `static/app.js` is the only hand-written
JavaScript; `htmx.min.js` and `plotly.min.js` are served locally.
