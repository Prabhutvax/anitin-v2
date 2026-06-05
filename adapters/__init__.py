"""adapters/__init__.py — Adapter registry."""
from utils.models import SourceType
from adapters.news_adapter import NewsAdapter
from adapters.youtube_adapter import YouTubeSentimentAdapter
from adapters.base import BaseSourceAdapter

_REGISTRY: dict[SourceType, BaseSourceAdapter] = {
    SourceType.NEWS: NewsAdapter(),
    SourceType.YOUTUBE_SENTIMENT: YouTubeSentimentAdapter(),
}


def get_adapter(source_type: SourceType) -> BaseSourceAdapter:
    adapter = _REGISTRY.get(source_type)
    if not adapter:
        raise ValueError(f"No adapter for source type: {source_type}")
    return adapter


def available_sources() -> list[str]:
    return [s.value for s in _REGISTRY]
