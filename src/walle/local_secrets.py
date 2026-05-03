"""Dotenv and Streamlit secrets bootstrap for API keys. See ``README.md`` in this package for pipeline context."""

from __future__ import annotations

import os
import re
from pathlib import Path

# walle/__file__ -> .../src/walle/local_secrets.py -> repo root is parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[2]
_STREAMLIT_SECRETS = _REPO_ROOT / ".streamlit" / "secrets.toml"


def load_repo_dotenv() -> None:
    """
    Load repo-root ``.env`` into the process environment if present.

    Uses ``override=False`` so values already set (e.g. Docker Compose ``env_file``,
    CI secrets, or ``export`` in the shell) win over file contents.
    """
    try:
        from dotenv import load_dotenv
    except ModuleNotFoundError:
        return
    path = _REPO_ROOT / ".env"
    if not path.is_file():
        return
    load_dotenv(dotenv_path=path, override=False)


def _is_placeholder_key(key: str) -> bool:
    k = key.strip()
    if not k:
        return True
    if k in ("sk-...", "sk-your-key-here", "changeme", "placeholder"):
        return True
    if k.startswith("sk-") and k.endswith("...") and len(k) < 24:
        return True
    return False


def _parse_secrets_toml_raw(text: str) -> dict[str, str]:
    """Parse minimal TOML string keys (no nested tables). Python 3.11+ tomllib; else regex."""
    out: dict[str, str] = {}
    try:
        import tomllib  # type: ignore[attr-defined]

        data = tomllib.loads(text)
        for k, v in data.items():
            if isinstance(v, str):
                out[str(k)] = v
        return out
    except ModuleNotFoundError:
        pass
    # Python 3.10: lines like KEY = "value" or KEY = 'value'
    for line in text.splitlines():
        m = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"([^"]*)"\s*$', line.strip())
        if m:
            out[m.group(1)] = m.group(2)
            continue
        m2 = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'([^']*)'\s*$", line.strip())
        if m2:
            out[m2.group(1)] = m2.group(2)
    return out


def bootstrap_openai_env_from_streamlit_secrets() -> None:
    """
    If OPENAI_API_KEY is unset, read it from repo-root .streamlit/secrets.toml
    (same file Streamlit loads). Does not override an existing env var.
    """
    load_repo_dotenv()
    if os.environ.get("OPENAI_API_KEY"):
        return
    if not _STREAMLIT_SECRETS.is_file():
        return
    try:
        raw = _STREAMLIT_SECRETS.read_text(encoding="utf-8")
    except OSError:
        return
    secrets = _parse_secrets_toml_raw(raw)
    key = secrets.get("OPENAI_API_KEY")
    if not key or _is_placeholder_key(key):
        return
    os.environ["OPENAI_API_KEY"] = key
