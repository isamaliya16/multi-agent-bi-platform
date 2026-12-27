<p align="center"><img src="docs/assets/title_bar.svg" alt="Enterprise Multi-Agent Business Intelligence Platform" width="100%"></p>

<div align="center">

![Status](https://img.shields.io/badge/Status-In%20Progress-D98E04?style=for-the-badge)
![Agents](https://img.shields.io/badge/Agents-7-4F8FD9?style=for-the-badge)
![Model](https://img.shields.io/badge/Model-qwen3.5%3A4b%20(Ollama)-8E75B2?style=for-the-badge)
![Runs](https://img.shields.io/badge/Runs-Locally%2C%20CPU-2E9E6B?style=for-the-badge)

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Jinja2](https://img.shields.io/badge/Jinja2-B41717?style=flat-square&logo=jinja&logoColor=white)
![HTMX](https://img.shields.io/badge/HTMX-3366CC?style=flat-square&logo=htmx&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=flat-square&logo=plotly&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat-square&logo=pandas&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-untested-2496ED?style=flat-square&logo=docker&logoColor=white)

**[🚀 Quick Start](#-quick-start)** · **[📂 Your Data](#-use-your-own-data)** · **[🧩 App Guide](#-app-guide)** · **[📈 Results](#-results)** · **[🧠 Glossary](#-glossary-for-beginners)** · **[📚 Docs](#-documentation)** · **[❓ FAQ](#-faq)** · **[🔧 Troubleshooting](#-troubleshooting)**

</div>

<p align="center"><img src="docs/assets/stat_cards.svg" alt="7 agents, 9 dashboard pages, 69 tests, 94 percent coverage" width="100%"></p>

## 🧭 Start Here

| I want to... | Go to |
|:---|:---|
| Run the app | [🚀 Quick Start](#-quick-start) |
| Understand each page | [🧩 App Guide](#-app-guide) |
| Analyse my own file | [📂 Use Your Own Data](#-use-your-own-data) |
| See what was measured | [📈 Results](#-results) |
| Learn words like *agent* or *token* | [🧠 Glossary](#-glossary-for-beginners) |
| Fix an error message | [🔧 Troubleshooting](#-troubleshooting) |

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## 🎯 About This Project

> Business data answers questions only if someone analyses it, explains it and checks it. This platform splits that job between **seven AI agents** and keeps **a person in charge** of what gets published.

You upload a sales file, ask a question in plain language, and get a reviewed report with charts and recommendations.

<div align="center">

| 1️⃣ Ask | 2️⃣ Analyse | 3️⃣ Approve |
|:---:|:---:|:---:|
| Upload CSV, Excel, PDF, Word or text and type your question | Figures are **calculated in code**; agents explain them and suggest actions | You **approve, request changes or reject**, then export |

</div>

### 🧭 How the pieces fit

<p align="center"><img src="docs/assets/architecture.svg" alt="Dashboard, backend, database, worker, model server and reports" width="100%"></p>

### 🔁 The agent workflow

<p align="center"><img src="docs/assets/workflow.svg" alt="Security, orchestrator, data analyst and research, strategy, reviewer, report and approval" width="100%"></p>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## 🚀 Quick Start

<details open>
<summary><b>Step by step</b></summary>

**0. Get the code:**

```bash
git clone https://github.com/isamaliya16/multi-agent-bi-platform.git
cd multi-agent-bi-platform
```

**1. Install** Python 3.12+, PostgreSQL 16 and [Ollama](https://ollama.com). PDF export also needs the Pango libraries (see WeasyPrint's installation notes, especially on Windows).

**2. Create the database** once, in `psql` as an administrator:

```sql
CREATE USER app WITH PASSWORD 'app';   -- local testing only
CREATE DATABASE bi OWNER app;
```

**3. Pull the model and start everything:**

```bash
ollama pull qwen3.5:4b
python scripts/start.py
```

The first run creates `.env`, installs packages, creates the tables, and starts the app (dashboard and API) and the worker. No Node.js needed.

**4. Open** http://localhost:8000, create your organisation (the first account is the admin), and try `evaluation/datasets/sales_2026.csv`. It is synthetic data with a planted Q3 decline.

</details>

<details>
<summary><b>✅ How do I know it works?</b></summary>

- http://127.0.0.1:8000/health returns `"status":"ok"`.
- A workflow moves from **queued** to **running** to **awaiting approval**.
- From the `backend` folder, `python ../scripts/check_llm.py` prints a pass rate for your model.

</details>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## 🧩 App Guide

```mermaid
flowchart TD
  A([Sign in]) --> B[Create workflow]
  B --> C[Workflow monitor]
  C --> D{Approve?}
  D -->|Approve| E[Reports: PDF, DOCX, HTML]
  D -->|Request changes| C
  D -->|Reject| F([Stopped])
  E --> G[Analytics]
```

| Page | What you do there | Who sees it |
|:---|:---|:---|
| **Overview** | Totals, success rate, recent workflows | Everyone |
| **Create workflow** | Upload files, write the request, set period and columns | Everyone |
| **Workflow monitor** | Follow tasks, read errors, give the approval decision | Everyone (deciding needs approval rights) |
| **Agents** | Runs, success rate and speed per agent | Everyone |
| **Prompt studio** | Version, compare, test and activate prompts | With prompt management rights |
| **Analytics** | KPIs, monthly trend, change by group, recommendations | Everyone |
| **Reports** | Preview and export | Everyone |
| **Audit** | Agent executions, errors, tool use, events | With audit rights |
| **Team** | Add employees, managers and admins | With user management rights |

### 🖼️ Screenshots

*The Python dashboard, shown with synthetic data and a scripted stand-in model, so token numbers are not from a real model.*

| Create workflow | Workflow monitor |
|:---:|:---:|
| ![Create workflow](docs/assets/screenshots/create.png) | ![Workflow monitor](docs/assets/screenshots/monitor.png) |
| **Analytics** | **Prompt studio** |
| ![Analytics](docs/assets/screenshots/analytics.png) | ![Prompt studio](docs/assets/screenshots/studio.png) |

<details>
<summary><b>🎓 A 5-minute tour for beginners</b></summary>

1. Open **Create workflow** and upload `sales_2026.csv`.
2. Press **Inspect** to see the columns.
3. Ask: *Why did revenue fall this quarter and what should we do?*
4. Watch the agents in **Workflow monitor**.
5. Open the report, check the figures, then **Approve**.
6. Export it from **Reports** and explore **Analytics**.

</details>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## 📂 Use Your Own Data

The sales analysis works on one table where each row is a record.

| Your file needs | Example | Notes |
|:---|:---|:---|
| A **date** column | `Order Date` | Needed to compare months or quarters |
| A **number** column | `Sales`, `Profit` | Its values are added up |
| Some **group** columns | `Region`, `Category` | Used to explain what changed |

In **Create workflow**, press **Inspect** to check the columns, then fill in **Comparison period**, **Date column** and **Value column** with the exact column names.

**Example request:**

```text
Analyse sales for the latest complete quarter against the previous quarter. Explain the change by region,
segment and category, and recommend practical actions with priority and risks. Use only figures from the
uploaded data and state any limitations.
```

<details>
<summary><b>My file has no number column (for example, a list of films)</b></summary>

Add a column such as `title_count` with `1` in every row, and choose it as the **Value column**. The totals then count rows. Say in your request that it is a count, not revenue, and ignore "average row value", which is always 1.

</details>

<details>
<summary><b>My data is spread over several sheets or covers many years</b></summary>

- Only the **first sheet** of an Excel file is read, so join the sheets into one table first.
- A long history with strong growth can flag many "unusual months", which makes the evidence long and the run slower. Keeping the recent years helps.

</details>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## 🤖 The Seven Agents

| Agent | Job |
|:---|:---|
| 🛡️ Security | Screens the request and file text for risky instructions |
| 🧭 Orchestrator | Classifies the request and plans the tasks |
| 📊 Data analyst | Explains the computed figures |
| 🔎 Research | Uses your documents, and web search if configured |
| 💡 Strategy | Recommends actions with priority and risks |
| ✅ Reviewer | Rejects unsupported numbers and weak claims |
| 📝 Report generator | Writes the summary and builds the report |

## 📈 Results

### Software checks

| Check | Result |
|:---|:---:|
| Tests on PostgreSQL 16 | ✅ 69 passed |
| Test coverage | ✅ 94 % |
| Browser journeys (Playwright for Python) | ✅ 2 passed |
| 500,000-row CSV workflow (scripted model) | ✅ about 6 s |
| Docker images | ⏳ Not built or run yet |
| Live web search, cloud deployment | ⏳ Not tested |

| One workflow on a 9,994-row sales CSV (real model, Windows) | ✅ Reached awaiting approval |

*The automated tests use a scripted model. They test the software, not the quality of an AI model.*

### Real model: `qwen3.5:4b` on Windows, one run of `check_llm.py`

| Agent | Scenarios | Pass rate | Average time |
|:---|:---:|:---:|:---:|
| Orchestrator | 16 | 88 % | 2.4 s |
| Security | 10 | 100 % | 1.8 s |
| Data analyst | 4 | 75 % | 5.2 s |
| Strategy | 3 | 100 % | 4.6 s |

> [!WARNING]
> These are small scenario sets run once. One scenario moves the data analyst score by 25 points. They are not accuracy claims.

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## 🧠 Glossary for Beginners

| Word | Plain meaning |
|:---|:---|
| **Agent** | A program step that asks the model to do one specific job |
| **Orchestrator** | The agent that decides which other agents are needed |
| **Workflow** | One request, from question to report |
| **Worker** | The background program that runs queued workflows |
| **Token** | A small piece of text; model limits are counted in tokens |
| **Prompt** | The instruction sent to the model |
| **Checkpoint** | Saved progress, so a stopped workflow can continue |
| **Human in the loop** | A person approves before anything is published |

## 📚 Documentation

| Doc | What is inside |
|:---|:---|
| [Architecture](docs/architecture.md) | Components and design choices |
| [Agents](docs/agent_documentation.md) | What each agent receives and returns |
| [Prompts](docs/prompt_documentation.md) | Prompt files and versioning |
| [API](docs/api_documentation.md) | Endpoints (interactive list at `/docs`) |
| [Security](docs/security.md) | Protections and known limits |
| [Deployment](docs/deployment.md) | Docker and hosting notes |
| [Testing report](docs/testing_report.md) | What was and was not verified |

## 📂 Project Structure

```text
├── backend/          FastAPI app, agents, LangGraph workflow, worker, migrations, tests
│   ├── app/web/      the dashboard in Python: routes, Jinja2 templates, static files
│   └── e2e/          browser tests
├── frontend/         older React dashboard (optional, `python scripts/start.py --react`)
├── prompts/          versioned YAML prompts, one folder per agent
├── evaluation/       test scenarios and synthetic sales data
├── scripts/          start.py, check_llm.py, make_sample_data.py
├── docker/           Dockerfiles and nginx settings
├── docs/             documentation and README pictures
├── docker-compose.yml
└── .env.example      settings template (.env is never committed)
```

## 🧰 Command Cheat Sheet

| I want to... | Command |
|:---|:---|
| Start everything | `python scripts/start.py` |
| Check the model (from `backend/`) | `python ../scripts/check_llm.py` |
| Create or update tables (from `backend/`) | `python -m alembic upgrade head` |
| Start only the worker (from `backend/`) | `python -m app.worker` |
| Run with Docker (untested) | `docker compose up -d --build` |
| Redraw the README pictures | `python docs/make_assets.py` |

<details>
<summary><b>🧪 Running the tests</b></summary>

Run `python scripts/start.py` once, activate `backend/.venv`, and create an empty test database `bi_test` (it is wiped on every run). Then, from `backend/`:

```bash
pip install -r requirements-dev.txt
# Mac/Linux
TEST_DATABASE_URL=postgresql+psycopg://app:app@localhost:5432/bi_test python -m pytest
# Windows PowerShell
$env:TEST_DATABASE_URL="postgresql+psycopg://app:app@localhost:5432/bi_test"; python -m pytest
```

Browser tests: run the app and worker against `tests/model_server.py` (`LLM_BASE_URL=http://127.0.0.1:11555/v1`), then:

```bash
pip install playwright
playwright install chromium
# Mac/Linux
E2E_URL=http://127.0.0.1:8000 python -m pytest e2e
# Windows PowerShell
$env:E2E_URL="http://127.0.0.1:8000"; python -m pytest e2e
```

</details>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## ❓ FAQ

<details>
<summary><b>Do I have to pay for anything?</b></summary>

No for local use: the default model runs on your computer through Ollama. A hosted model API or a cloud server may cost money.
</details>

<details>
<summary><b>Can the AI change the numbers?</b></summary>

Figures are calculated by code. The reviewer checks numbers in the agents' text against that evidence. Still read the report before approving it.
</details>

<details>
<summary><b>Is it ready for real company data on the internet?</b></summary>

Not yet. There has been no penetration test, and there is no password reset or MFA. Add HTTPS, strong secrets and set `ALLOW_ORG_SIGNUP=false` first. See [Security](docs/security.md).
</details>

## 🔧 Troubleshooting

<details>
<summary><b>Request failed (502) on sign-up or sign-in</b></summary>

The backend is not running. Start it with `python scripts/start.py` and check http://127.0.0.1:8000/health.
</details>

<details>
<summary><b>relation "permissions" does not exist</b></summary>

The tables were not created. From `backend/`, run `python -m alembic upgrade head`.
</details>

<details>
<summary><b>Workflow stays "queued"</b></summary>

The worker is not running. Run `python -m app.worker` from `backend/`, with the virtual environment active.
</details>

<details>
<summary><b>Workflow "failed"</b></summary>

Open it in **Workflow monitor**. The red message and the **Error** column of the timeline give the reason.
</details>

<details>
<summary><b>Model unavailable: cannot reach the model server (ConnectError)</b></summary>

Ollama is not running. Start the Ollama app (or `ollama serve`) and check that http://localhost:11434 shows `Ollama is running`. Then open the workflow and press **Resume from last checkpoint**.
</details>

<details>
<summary><b>Column '...' (value_column) is not in the dataset</b></summary>

The ticked file does not have that column. Press **Inspect**, then create a **new** workflow with the right file and exact column name. Resume keeps the old file and settings.
</details>

<details>
<summary><b>WinError 10048 (port 8000 already in use)</b></summary>

Another backend is already running. Close the old terminal window, then start again.
</details>

<p align="center"><img src="docs/assets/divider.svg" alt="" width="100%"></p>

## 👤 Author

<div align="center">

### **Ayush Isamaliya**
*Generative AI · Multi-Agent Systems · Python · FastAPI*

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/isamaliya16/)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/ayush-isamaliya-686533312/)

</div>
