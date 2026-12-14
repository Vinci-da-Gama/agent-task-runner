"""Single source of truth for every key.

Keys live only in the .env file at the repository root (git-ignored, template in .env.example).
Every piece of code that needs a key must go through this module; do not read environment
variables directly anywhere else.

GitHub Actions has no such file: CI injects environment variables with the same names from
repository secrets, and load_dotenv(override=False) never overrides variables that already
exist in the process, so local and CI use the same code.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> parents[2] is the repository root
REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPO_ROOT / ".env"

# override=False: variables already present in the process (e.g. CI secrets) win;
# locally the .env file is used
load_dotenv(ENV_FILE, override=False)


def get(name: str, default: str = "") -> str:
    """Read one variable (from the root .env, or an env var injected by CI)."""
    return (os.getenv(name) or default).strip()


def anthropic_api_key() -> str:
    """Claude API key."""
    return get("ANTHROPIC_API_KEY")


def supabase_url() -> str:
    return get("SUPABASE_URL")


def supabase_secret_key() -> str:
    return get("SUPABASE_SECRET_KEY")


def allowed_origins() -> list[str]:
    """Frontend origins allowed to call the backend (comma separated)."""
    raw = get("ALLOWED_ORIGINS", "http://localhost:3000")
    return [o.strip() for o in raw.split(",") if o.strip()]
