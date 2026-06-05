"""adapters/base.py — Base class all source adapters must implement."""
from abc import ABC, abstractmethod
from utils.models import ResearchBundle


class BaseSourceAdapter(ABC):

    @abstractmethod
    def fetch(self, topic: str, limit: int = 8) -> ResearchBundle:
        """Fetch research documents for a topic. Must return a ResearchBundle."""
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """Return True if the source appears reachable."""
        pass

    # ── Shared helpers ──────────────────────────────────────────────────────

    def _get_headers(self) -> dict:
        return {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    def normalize_engagement(self, raw: float, max_val: float) -> float:
        if max_val <= 0:
            return 0.5
        return min(raw / max_val, 1.0)
