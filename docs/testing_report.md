# Testing report (23 December 2026)

| Area | Status |
| --- | --- |
| Backend: 57 tests on real PostgreSQL 16, 93% line coverage, Python 3.12 and 3.13 | Tested |
| API + worker as separate processes, HTML/PDF/DOCX export | Tested |
| Dashboard: type check, 3 unit tests, 2 Chromium journeys calling all 36 API endpoints | Tested |
| `scripts/start.py` on a fresh copy | Tested on Linux only |
| All agent behaviour | Tested with a scripted stand-in model only |
| Real model (Qwen or hosted) quality, latency, structured output | Not tested: run `scripts/check_llm.py` |
| Live web search (Tavily, SearXNG) | Not tested: simulated responses only |
| Docker Compose and cloud deployment | Not tested |
| Two workers, one force-killed with 10 workflows queued: all finished, one report each | Tested (stand-in model) |
| 500,000-row CSV: upload, inspect and workflow | Tested |
| Windows and macOS (everything ran on Linux) | Not tested |
| Many simultaneous users, long-running load | Not tested |

## Later run on the owner's computer (December 2026, Windows, qwen3.5:4b)
`scripts/check_llm.py`, one run: orchestrator 14/16, security 10/10, data analyst 3/4, strategy 3/3.
One workflow on a 9,994-row sales CSV reached "awaiting approval". This is a small sample, not an accuracy measure.

## Python dashboard (26 December 2026, Linux)
- 12 page tests (`tests/test_web.py`): every page and button, roles, CSRF, headers, escaping. Total: 69 tests.
- 2 Chromium journeys (`e2e/test_browser.py`, Playwright for Python) with no console errors, including chart
  hover, uploads, downloads, timed refresh and a 390 px wide screen. Scripted stand-in model.
- Not tested: Firefox, Safari, Windows, Docker.
