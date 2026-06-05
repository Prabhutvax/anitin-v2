"""
adapters/youtube_adapter.py

Fetches top YouTube videos for a topic, then pulls the most-liked comments.
Uses youtube-comment-downloader — no API key required.
"""
import re
import time
import random
from datetime import datetime
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from adapters.base import BaseSourceAdapter
from utils.models import ResearchBundle, ResearchDocument, SourceType


class YouTubeSentimentAdapter(BaseSourceAdapter):

    YT_SEARCH = "https://www.youtube.com/results?search_query={query}&sp=CAISAhAB"
    TIMEOUT = 15

    def fetch(self, topic: str, limit: int = 5) -> ResearchBundle:
        print(f"[YouTubeAdapter] Fetching sentiment for: {topic}")
        documents = []

        video_ids = self._search_videos(topic, count=6)
        if not video_ids:
            print("[YouTubeAdapter] No videos found")
            return ResearchBundle(
                topic=topic,
                source_type=SourceType.YOUTUBE_SENTIMENT,
                documents=[],
                fetched_at=datetime.utcnow().isoformat(),
            )

        for vid_id in video_ids[:limit]:
            time.sleep(random.uniform(1.0, 2.5))
            comments = self._fetch_comments(vid_id, max_comments=30)
            if comments:
                content = self._aggregate(topic, comments)
                documents.append(ResearchDocument(
                    title=f"YouTube audience reactions about {topic} (video: {vid_id})",
                    content=content,
                    engagement_score=0.85,
                    source=SourceType.YOUTUBE_SENTIMENT,
                    source_url=f"https://www.youtube.com/watch?v={vid_id}",
                    metadata={"video_id": vid_id, "comment_count": len(comments)},
                ))

        print(f"[YouTubeAdapter] Collected {len(documents)} sentiment docs")
        return ResearchBundle(
            topic=topic,
            source_type=SourceType.YOUTUBE_SENTIMENT,
            documents=documents,
            fetched_at=datetime.utcnow().isoformat(),
        )

    # ── Private methods ───────────────────────────────────────────────────────

    def _search_videos(self, topic: str, count: int) -> list[str]:
        url = self.YT_SEARCH.format(query=topic.replace(" ", "+"))
        try:
            resp = httpx.get(url, headers=self._get_headers(), timeout=self.TIMEOUT)
            # YouTube embeds video IDs in initial data JSON
            matches = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', resp.text)
            seen, ids = set(), []
            for vid in matches:
                if vid not in seen:
                    seen.add(vid)
                    ids.append(vid)
                if len(ids) >= count:
                    break
            print(f"[YouTubeAdapter] Found {len(ids)} videos")
            return ids
        except Exception as e:
            print(f"[YouTubeAdapter] Video search failed: {e}")
            return []

    def _fetch_comments(self, video_id: str, max_comments: int) -> list[dict]:
        """
        Uses youtube-comment-downloader (pip install youtube-comment-downloader).
        Falls back to scraping the page if the library isn't installed.
        """
        try:
            from youtube_comment_downloader import YoutubeCommentDownloader, SORT_BY_POPULAR
            downloader = YoutubeCommentDownloader()
            comments = []
            url = f"https://www.youtube.com/watch?v={video_id}"
            for c in downloader.get_comments_from_url(url, sort_by=SORT_BY_POPULAR):
                if c.get("text", "").strip():
                    comments.append(c)
                if len(comments) >= max_comments:
                    break
            return comments
        except ImportError:
            print("[YouTubeAdapter] youtube-comment-downloader not installed; using page scrape fallback")
            return self._scrape_comments_fallback(video_id, max_comments)
        except Exception as e:
            print(f"[YouTubeAdapter] Comment fetch failed for {video_id}: {e}")
            return []

    def _scrape_comments_fallback(self, video_id: str, max_comments: int) -> list[dict]:
        """
        Basic fallback: pulls the video page and extracts any visible text.
        YouTube renders comments via JS, so this rarely gets real comments —
        it will at least get the video title/description as research material.
        """
        try:
            url = f"https://www.youtube.com/watch?v={video_id}"
            resp = httpx.get(url, headers=self._get_headers(), timeout=self.TIMEOUT)

            # Extract video title from page
            title_match = re.search(r'"title":\{"runs":\[\{"text":"([^"]+)"', resp.text)
            desc_match = re.search(r'"shortDescription":"([^"]{50,500})"', resp.text)

            comments = []
            if title_match:
                comments.append({"text": f"Video: {title_match.group(1)}", "votes": 999})
            if desc_match:
                desc = desc_match.group(1).replace("\\n", " ")
                comments.append({"text": desc, "votes": 500})

            return comments[:max_comments]
        except Exception as e:
            print(f"[YouTubeAdapter] Scrape fallback failed: {e}")
            return []

    def _aggregate(self, topic: str, comments: list[dict]) -> str:
        """Combine comments into a research text block."""
        sorted_comments = sorted(comments, key=lambda c: c.get("votes", 0), reverse=True)
        top = [c.get("text", "").strip() for c in sorted_comments[:20] if c.get("text")]
        header = f"What YouTube viewers are saying about {topic}:\n\n"
        return header + "\n\n".join(f'• {t}' for t in top if t)

    def health_check(self) -> bool:
        try:
            r = httpx.get("https://www.youtube.com", timeout=8)
            return r.status_code == 200
        except:
            return False
