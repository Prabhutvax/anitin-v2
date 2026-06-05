"""
agents/research_agent.py — Stage 1

Calls the appropriate adapter, deduplicates results, ranks by engagement.
Returns a clean ResearchBundle ready for the Script Agent.
"""
from datetime import datetime

import adapters
import utils.cache as cache
from utils.models import ResearchBundle, ResearchDocument, SourceType


class ResearchAgent:

    def run(self, topic: str, source_type: SourceType, use_cache: bool = True) -> ResearchBundle:
        print(f"\n{'='*50}")
        print(f"[ResearchAgent] Topic: {topic} | Source: {source_type.value}")
        print(f"{'='*50}")

        # Check cache first
        if use_cache:
            cached = cache.load_research(topic, source_type.value)
            if cached:
                print(f"[ResearchAgent] Using cached research ({len(cached.documents)} docs)")
                return cached

        # Fetch fresh
        adapter = adapters.get_adapter(source_type)
        bundle = adapter.fetch(topic)

        if not bundle.documents:
            print("[ResearchAgent] ⚠  No documents fetched — using empty bundle")
            bundle.fetched_at = datetime.utcnow().isoformat()
            return bundle

        # Deduplicate by content fingerprint
        bundle.documents = self._deduplicate(bundle.documents)

        # Rank by engagement score (desc)
        bundle.documents = sorted(bundle.documents, key=lambda d: d.engagement_score, reverse=True)

        # Keep top 5 for script generation
        bundle.documents = bundle.documents[:5]

        print(f"[ResearchAgent] ✓ {len(bundle.documents)} documents ranked and ready")

        # Cache result
        if use_cache:
            cache.save_research(topic, source_type.value, bundle)

        return bundle

    def _deduplicate(self, docs: list[ResearchDocument]) -> list[ResearchDocument]:
        seen, unique = set(), []
        for doc in docs:
            # Fingerprint = first 120 chars of content, lowercased
            fp = doc.content[:120].lower().strip()
            if fp not in seen and len(doc.content) > 100:
                seen.add(fp)
                unique.append(doc)
        print(f"[ResearchAgent] Deduplication: {len(docs)} → {len(unique)} docs")
        return unique

    def summarize_for_script(self, bundle: ResearchBundle) -> str:
        """Format research bundle into a prompt-ready text block."""
        parts = []
        for i, doc in enumerate(bundle.documents, 1):
            snippet = doc.content[:800].strip()
            parts.append(f"[Source {i}] {doc.title}\n{snippet}")
        return "\n\n".join(parts)
