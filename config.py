"""
config.py — Loads all settings from .env
Import this everywhere instead of reading os.environ directly.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── LLM ─────────────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
USE_OLLAMA: bool = os.getenv("USE_OLLAMA", "0") == "1"
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

# ── Visual APIs ──────────────────────────────────────────────────────────────
PEXELS_API_KEY: str = os.getenv("PEXELS_API_KEY", "")
PIXABAY_API_KEY: str = os.getenv("PIXABAY_API_KEY", "")

# ── Voice ────────────────────────────────────────────────────────────────────
DEFAULT_VOICE: str = os.getenv("DEFAULT_VOICE", "en-US-ChristopherNeural")

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / os.getenv("OUTPUT_DIR", "outputs")
TEMP_DIR = BASE_DIR / os.getenv("TEMP_DIR", "temp")
CACHE_DIR = BASE_DIR / os.getenv("CACHE_DIR", "cache")
VISUAL_CACHE_DIR = CACHE_DIR / "visuals"
RESEARCH_CACHE_DIR = CACHE_DIR / "research"
ASSETS_DIR = BASE_DIR / "assets"
MUSIC_DIR = ASSETS_DIR / "music"
PROMPTS_DIR = BASE_DIR / "prompts"

# ── Video ────────────────────────────────────────────────────────────────────
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30

# Create all directories on import
for d in [OUTPUT_DIR, TEMP_DIR, VISUAL_CACHE_DIR, RESEARCH_CACHE_DIR, ASSETS_DIR, MUSIC_DIR, PROMPTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)


def validate():
    """Call at startup to warn about missing config."""
    warnings = []
    if not ANTHROPIC_API_KEY and not USE_OLLAMA:
        warnings.append("No LLM configured. Set ANTHROPIC_API_KEY or USE_OLLAMA=1 in .env")
    if not PEXELS_API_KEY:
        warnings.append("PEXELS_API_KEY not set — visual retrieval will rely on Pixabay/fallback only")
    if not PIXABAY_API_KEY:
        warnings.append("PIXABAY_API_KEY not set — visual retrieval may produce fallback frames")
    for w in warnings:
        print(f"[config] ⚠  {w}")
    return len(warnings) == 0
