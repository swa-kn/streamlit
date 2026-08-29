"""
Startup helper — load environment variables before any other import.

Priority order:
  1. Already-set environment variables (highest priority)
  2. Streamlit secrets (when running on Streamlit Community Cloud)
  3. .env file (local development)
"""
import os
from pathlib import Path


def load_env() -> None:
    """
    Load configuration from .env (local) and Streamlit secrets (cloud).
    Safe to call multiple times.
    """
    # ── 1. Load .env for local development ────────────────────────────────────
    try:
        from dotenv import load_dotenv
        env_path = Path(__file__).parent / ".env"
        if env_path.exists():
            load_dotenv(env_path)
    except ImportError:
        pass  # python-dotenv not installed; rely on system env vars

    # ── 2. Promote Streamlit secrets into os.environ (Streamlit Cloud) ────────
    # On Streamlit Community Cloud, secrets are in st.secrets — not os.environ.
    # We copy them so the rest of the codebase can use os.getenv() uniformly.
    try:
        import streamlit as st
        for key in (
            "OPENAI_API_KEY", "OPENAI_BASE_URL",
            "WATSONX_API_KEY", "WATSONX_URL", "WATSONX_PROJECT_ID",
            "LLM_PROVIDER", "MOCK_LLM",
        ):
            if key not in os.environ:
                val = st.secrets.get(key)
                if val:
                    os.environ[key] = str(val)
    except Exception:
        pass  # not running inside Streamlit, or secrets not set
