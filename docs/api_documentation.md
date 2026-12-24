# API

Interactive documentation: `/docs`. All routes except register and login need `Authorization: Bearer <token>`.

Responses: `{"data": ..., "meta": {...}}` or `{"error": {"status", "message", "details"}}`.

| Method | Path | Area |
| --- | --- | --- |
| GET | `/health` | health |
| POST | `/api/auth/register` | authentication |
| POST | `/api/auth/login` | authentication |
| POST | `/api/auth/logout` | authentication |
| GET | `/api/auth/me` | authentication |
| POST | `/api/users` | authentication |
| GET | `/api/users` | authentication |
| POST | `/api/files` | data |
| GET | `/api/files` | data |
| GET | `/api/files/{document_id}/inspect` | data |
| DELETE | `/api/files/{document_id}` | data |
| POST | `/api/workflows` | workflows |
| GET | `/api/workflows` | workflows |
| GET | `/api/workflows/{workflow_id}` | workflows |
| POST | `/api/workflows/{workflow_id}/start` | workflows |
| POST | `/api/workflows/{workflow_id}/cancel` | workflows |
| POST | `/api/workflows/{workflow_id}/resume` | workflows |
| POST | `/api/workflows/{workflow_id}/decision` | approval |
| GET | `/api/reports` | reporting |
| GET | `/api/reports/{report_id}` | reporting |
| GET | `/api/reports/{report_id}/export` | reporting |
| GET | `/api/prompts/{agent}` | prompts |
| POST | `/api/prompts/{agent}/versions` | prompts |
| POST | `/api/prompts/versions/{version_id}/activate` | prompts |
| GET | `/api/prompts/compare/{first}/{second}` | prompts |
| POST | `/api/prompts/versions/{version_id}/test` | prompts |
| GET | `/api/evaluations/cases/{agent}` | evaluation |
| POST | `/api/evaluations` | evaluation |
| GET | `/api/evaluations` | evaluation |
| GET | `/api/evaluations/{run_id}` | evaluation |
| GET | `/api/stats/overview` | monitoring |
| GET | `/api/agents` | agents |
| GET | `/api/agents/{name}` | agents |
| GET | `/api/audit/logs` | monitoring |
| GET | `/api/audit/executions` | monitoring |
| GET | `/api/audit/tool-calls` | monitoring |
| GET | `/api/analytics` | reporting |
