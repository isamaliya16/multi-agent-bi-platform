# Testing report (23 December 2026)

| Area | Status |
| --- | --- |
| Backend: 57 tests on real PostgreSQL 16, 93% line coverage, Python 3.12 and 3.13 | Tested |
| API + worker as separate processes, HTML/PDF/DOCX export | Tested |
| Dashboard: type check, 3 unit tests, 2 Chromium journeys calling all 36 API endpoints | Tested |
| Same journeys on the dev server, production build and separate origins (CORS) | Tested |
| `scripts/start.py` on a fresh copy | Tested on Linux only |
| All agent behaviour | Tested with a scripted stand-in model only |
| Real model (Qwen or hosted) quality, latency, structured output | Not tested: run `scripts/check_llm.py` |
| Live web search (Tavily, SearXNG) | Not tested: simulated responses only |
| Docker Compose and cloud deployment | Not tested |
| Two workers, one force-killed with 10 workflows queued: all finished, one report each | Tested (stand-in model) |
| 500,000-row CSV: upload, inspect and workflow | Tested |
| Windows and macOS (everything ran on Linux) | Not tested |
| Many simultaneous users, long-running load | Not tested |
