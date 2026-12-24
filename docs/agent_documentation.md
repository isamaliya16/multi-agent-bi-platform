# Agents

| Agent | Model does | Code does |
| --- | --- | --- |
| security | second opinion on the request | pattern blocking, PII masking, audit |
| orchestrator | classify and draft the plan | correct the plan against attached files, create tasks |
| data_analyst | explain metrics | every calculation and chart |
| research | summarise excerpts | document search, web search, source filtering |
| strategy | recommendations | (checked by the reviewer) |
| reviewer | logic and completeness | evidence IDs exist, numbers match, no guarantees |
| report_generator | executive summary | number check, assembly, HTML/PDF/DOCX |

Contracts are in `backend/app/schemas/agent.py`. Agents never message each other; they write to shared graph state.
