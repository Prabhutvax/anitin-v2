"""
utils/cache.py — Simple file-based cache.
No database, no Redis. Just JSON files for research, paths for visuals.
"""
import json
import hashlib
import pickle
from pathlib import Path
from typing import Any, Optional
import config


def _make_key(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()


# ── Research Cache ────────────────────────────────────────────────────────────

def save_research(topic: str, source_type: str, bundle) -> None:
    """Pickle a ResearchBundle to disk."""
    key = _make_key(f"{topic}:{source_type}")
    path = config.RESEARCH_CACHE_DIR / f"{key}.pkl"
    with open(path, "wb") as f:
        pickle.dump(bundle, f)
    print(f"[cache] Research saved → {path.name}")


def load_research(topic: str, source_type: str) -> Optional[Any]:
    """Load a cached ResearchBundle. Returns None if not cached."""
    key = _make_key(f"{topic}:{source_type}")
    path = config.RESEARCH_CACHE_DIR / f"{key}.pkl"
    if path.exists():
        print(f"[cache] Research cache hit → {path.name}")
        with open(path, "rb") as f:
            return pickle.load(f)
    return None


# ── Visual Cache ──────────────────────────────────────────────────────────────

def get_visual_cache_path(prompt: str, ext: str = "jpg") -> Path:
    """Return the cache path for a visual prompt. File may not exist yet."""
    key = _make_key(prompt)
    return config.VISUAL_CACHE_DIR / f"{key}.{ext}"


def visual_is_cached(prompt: str, ext: str = "jpg") -> bool:
    return get_visual_cache_path(prompt, ext).exists()


def get_cached_visual_path(prompt: str) -> Optional[str]:
    """
    Returns local path string if cached (tries jpg then mp4).
    Returns None if not cached.
    """
    for ext in ("jpg", "png", "mp4"):
        p = get_visual_cache_path(prompt, ext)
        if p.exists():
            print(f"[cache] Visual cache hit: {p.name}")
            return str(p)
    return None
