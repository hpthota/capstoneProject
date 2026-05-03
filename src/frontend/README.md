# WALLE Streamlit frontend

Run from **repository root** so policy excerpts resolve next to the repo:

```bash
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=src python -m streamlit run src/frontend/app.py
```

If you see `command not found: streamlit`, either run the line above (`python -m streamlit`) or ensure `pip install -r requirements.txt` ran inside this venv.

The app uses `walle.agent.Agent` (same path as the CLI). Choose a **prompt strategy** in the sidebar. Set `OPENAI_API_KEY` in the environment or in `.streamlit/secrets.toml`.

```toml
# .streamlit/secrets.toml
OPENAI_API_KEY = "sk-..."
```
