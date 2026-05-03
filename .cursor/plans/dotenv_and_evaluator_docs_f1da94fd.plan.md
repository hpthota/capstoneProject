---
name: Dotenv and evaluator docs
overview: "Add `python-dotenv`, load repo-root `.env` for local Streamlit/CLI runs (without overriding existing env or Docker-injected vars), and document a clear capstone-evaluator path: `.env` setup, Docker Compose for wm_api + app, policy index build, and verification URLs—without committing secrets."
todos:
  - id: dep-dotenv
    content: Add python-dotenv to requirements.txt
    status: completed
  - id: load-dotenv-helper
    content: Implement load_repo_dotenv() in src/walle/local_secrets.py (override=False, repo-root .env)
    status: completed
  - id: wire-streamlit-cli
    content: Call load_repo_dotenv() early in src/frontend/app.py (before walle imports); optionally in src/walle/cli.py main()
    status: completed
  - id: readme-evaluator
    content: "Add Capstone evaluator runbook to src/README.md: Docker Compose + root .env (never commit); explicit 'no API key in submission' + where evaluator adds key; index-build; adjust secrets wording"
    status: completed
  - id: phase8-findings-note
    content: One-line consistency update in src/phase8_findings.md about .env + dotenv
    status: completed
isProject: false
---

# Dotenv + evaluator README plan

## Goals
- Local `streamlit run` should pick up `OPENAI_API_KEY` (and other vars) from a **repo-root `.env`** created from [`.env.example`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/.env.example), since Streamlit does not auto-load `.env`.
- **Do not** put real keys in `.env.example`; keep `.env` gitignored (already in [`.gitignore`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/.gitignore)).
- Document a **capstone evaluator** runbook in [`src/README.md`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/README.md) for Compose-based startup of **wm_api + Streamlit**, plus one-time index build and sanity checks.

## Implementation

### 1) Add dependency
- Add `python-dotenv` to [`requirements.txt`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/requirements.txt) with a conservative lower bound (e.g. `python-dotenv>=1.0.0`).

### 2) Centralize `.env` loading (single helper)
- Extend [`src/walle/local_secrets.py`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/walle/local_secrets.py) with a small function like `load_repo_dotenv()` that:
  - Resolves repo root the same way the file already does (`Path(__file__).resolve().parents[2]`).
  - Calls `load_dotenv(dotenv_path=repo_root / ".env", override=False)` so **existing process env wins** (important for Docker Compose `env_file` and CI).
  - Is safe if `.env` is missing (no-op).

### 3) Wire loading at the right import order
- Update [`src/frontend/app.py`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/frontend/app.py):
  - After `sys.path` insertion for `src/`, import and call `load_repo_dotenv()` **before** importing `walle.*` modules (today `walle` imports happen immediately after Streamlit import; reorder so dotenv runs first).
- Optional but recommended for parity: call `load_repo_dotenv()` at the start of [`src/walle/cli.py`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/walle/cli.py) `main()` so `python -m walle ...` also benefits without manual `export`.

### 4) Clarify precedence in docs (evaluator-facing)
- In [`src/README.md`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/README.md), add a **“Capstone evaluator quickstart (Docker Compose)”** section near the top (after Setup / Environment) that states the precedence:
  1. Process environment / Compose `env_file`
  2. Repo `.env` via `python-dotenv` (local runs)
  3. `.streamlit/secrets.toml` fallback via existing [`bootstrap_openai_env_from_streamlit_secrets()`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/walle/local_secrets.py)

**Submission vs evaluation (must be explicit for the capstone evaluator)**  
The submitted artifact must **not** include a real `OPENAI_API_KEY`. Document this plainly in `src/README.md`:

- **Where the evaluator adds the key (after checkout):** create a file named **`.env` in the repository root** (same directory as `docker-compose.yml`), by copying [`.env.example`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/.env.example) and setting `OPENAI_API_KEY=...` there. `.env` is gitignored and must **not** be committed or pasted into the submission bundle.
- **What must never hold a real key:** [`.env.example`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/.env.example) (template only), any README/markdown, screenshots, or zip exports.
- **Alternative for evaluators who prefer Streamlit secrets:** they may create **local-only** `.streamlit/secrets.toml` with `OPENAI_API_KEY = "..."` (also gitignored); call out that this is optional once dotenv + `.env` are in place.
- **Docker Compose path:** evaluators run `docker compose up --build` **after** creating root `.env`, because [`docker-compose.yml`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/docker-compose.yml) uses `env_file: - .env` for `walle_app`.
- **Non-Docker local Streamlit:** after `pip install`, same root `.env` + `python-dotenv` load before imports; optionally `export OPENAI_API_KEY=...` in the shell instead.

Include exact commands:
- `cp .env.example .env` and edit `OPENAI_API_KEY=...` (**never commit** `.env`).
- `docker compose up --build` using existing [`docker-compose.yml`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/docker-compose.yml) (`env_file: .env` for `walle_app`, `WM_API_BASE_URL=http://wm_api:8000` override).
- **Policy index**: document the realistic paths:
  - **Host-built index** (simplest with current volume mounts): from repo root with venv + `OPENAI_API_KEY` set, run `PYTHONPATH=src python -m walle index-build` so `./src/walle/chroma_store` is populated before/with Compose.
  - **Alternative** (optional follow-up, only if you want zero host steps): `docker compose run --rm walle_app ...` one-off index build—only add if you want to expand scope; default plan keeps host index build to avoid Dockerfile changes.

Include evaluator verification:
- `http://127.0.0.1:8000/health` and `http://127.0.0.1:8501/`
- Mention optional `bash scripts/check_local_stack.sh` if still accurate.

**Does the evaluator have to start wm_api and Streamlit separately?**  
- **No, if they use Docker Compose:** [`docker-compose.yml`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/docker-compose.yml) defines **both** `wm_api` and `walle_app`; `walle_app` has `depends_on` with `condition: service_healthy` on wm_api, so **one command** starts the full stack (e.g. `docker compose up --build`, or detached `docker compose up --build -d` as in [`scripts/start_local_stack.sh`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/scripts/start_local_stack.sh)). That is the recommended evaluator path in README.
- **Yes, if they run without Docker:** they need the mock API listening (e.g. `uvicorn ...` in `wm_api/`) **and** Streamlit in another process, unless they use a small wrapper script (feasible: background uvicorn + foreground streamlit; trade-offs: signal handling, log interleaving, Windows vs Unix). Document Compose as the one-command default; mention two-terminal manual dev as optional.

### 5) Light consistency updates (minimal)
- Tweak the existing “put key in `.streamlit/secrets.toml`” sentence in [`src/README.md`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/README.md) to reflect **`.env` preferred for Compose + local**, secrets optional.
- If [`src/phase8_findings.md`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/src/phase8_findings.md) mentions secrets only via Streamlit, add one sentence that `.env` is now supported for local dev via dotenv (workspace rule ties Phase 8 docs together).

## Notes / constraints
- **Plan file** [`phase_8_readiness_plan_bb3c4812.plan.md`](/Users/h0t01cp/.cursor/plans/phase_8_readiness_plan_bb3c4812.plan.md) will not be edited.
- No secrets committed; `.env.example` remains placeholders only.

## Evaluator: Excel / SQLite (wm_api) vs policy Chroma (WALLE) — how it works

These are **two different** persistence layers; evaluators should not confuse them.

### 1) Mock OMS SQLite (`wm_api`, tool backend)

- **Source of truth for seeding:** the workbook under `wm_api/` (default filename in [`wm_api/app/config.py`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/wm_api/app/config.py): `customer_support_ai_support_resolution_agent_dummy_dataset_100x.xlsx`, overridable via `WM_API_XLSX`).
- **SQLite file:** default `wm_api/data/cx_mock.db` (overridable via `WM_API_DB`).
- **Docker image build:** [`wm_api/Dockerfile`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/wm_api/Dockerfile) runs `python scripts/seed_from_xlsx.py` during `docker build`, which reads the XLSX and **creates/populates** `cx_mock.db` **inside the image**. The evaluator does **not** manually “load SQLite” or run SQL; they only need the **XLSX present in the submitted tree** at the expected path (or document `WM_API_XLSX` override) so the image build can seed.
- **Local (non-Docker) wm_api:** evaluator runs `python scripts/seed_from_xlsx.py` once from `wm_api/` (per existing [`wm_api/README.md`](/Users/h0t01cp/Documents/IITM%20Agentic%20AI/Capstone/capstoneProject/wm_api/README.md)) before `uvicorn`, if they are not using the Dockerfile build step.

### 2) Policy vector index (WALLE RAG, Chroma)

- **Separate from Excel/SQLite:** built from markdown/text under repo `Policy Documents/` via `PYTHONPATH=src python -m walle index-build`, producing data under `src/walle/chroma_store/` (gitignored).
- **Evaluator expectation:** document that after setting `OPENAI_API_KEY`, they run **one** index-build on the host (simplest with current compose volume mounts for `./src/walle/chroma_store`) **or** a documented `docker compose run ...` one-off if we add it later. This is **not** “indexing the SQLite database”; it is embedding the **policy corpus**.

README should state clearly: **submit XLSX + policy docs**; **do not submit** `.db` unless course allows (usually gitignored); evaluators get SQLite via seed script or Docker build.

## Quick verification (after implementation)
- `pip install -r requirements.txt`
- Create `.env` with a dummy value, run `PYTHONPATH=src python -c "from walle.local_secrets import load_repo_dotenv; load_repo_dotenv(); import os; print('set' if os.getenv('OPENAI_API_KEY') else 'unset')"` (or equivalent smoke).
- Run Streamlit locally without exporting env in shell and confirm ReAct path sees key (manual smoke).
