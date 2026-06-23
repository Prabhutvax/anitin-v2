"""
adapters/news_adapter.py

Scrapes Google News for a topic, then fetches the top articles.
No API key required.
"""
import time
import random
import re
from datetime import datetime
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from adapters.base import BaseSourceAdapter
from utils.models import ResearchBundle, ResearchDocument, SourceType


class NewsAdapter(BaseSourceAdapter):

    GNEWS_SEARCH = "https://news.google.com/search?q={query}&hl=en-US&gl=US&ceid=US:en"
    TIMEOUT = 15

    def fetch(self, topic: str, limit: int = 8) -> ResearchBundle:
        print(f"[NewsAdapter] Fetching news for: {topic}")
        documents = []
        articles = self._search_articles(topic, limit)

        with httpx.Client(headers=self._get_headers(), follow_redirects=True, timeout=self.TIMEOUT) as client:
            for url, title in articles:
                time.sleep(random.uniform(0.8, 2.0))  # polite rate limit
                content = self._fetch_article(client, url)
                if not content: 
                    content = title 
                documents.append(ResearchDocument(
                    title=title,
                    content=content[:4000],
                    engagement_score=0.75,
                    source=SourceType.NEWS,
                    source_url=url,
                    published_at=datetime.utcnow().isoformat(),
                ))
                if len(documents) >= limit:
                    break

        print(f"[NewsAdapter] Collected {len(documents)} articles")
        return ResearchBundle(
            topic=topic,
            source_type=SourceType.NEWS,
            documents=documents,
            fetched_at=datetime.utcnow().isoformat(),
        )

    def _search_articles(self, topic: str, limit: int) -> list[tuple[str, str]]:
        url = self.GNEWS_SEARCH.format(query=topic.replace(" ", "+"))
        try:
            resp = httpx.get(url, headers=self._get_headers(), follow_redirects=True, timeout=self.TIMEOUT)
            soup = BeautifulSoup(resp.text, "html.parser")
            results = []

            for a in soup.find_all("a", href=True):
                href = a["href"]
                # Google News links look like ./articles/... or /articles/...
                if "articles" in href or "/read/" in href:
                    title_text = a.get_text(strip=True)
                    if len(title_text) > 20:
                        full_url = self._resolve_gnews_url(href)
                        if full_url:
                            results.append((full_url, title_text))
                if len(results) >= limit:
                    break

            # Fallback: try a simple DuckDuckGo news search if Google returned nothing
            if not results:
                results = self._ddg_news_fallback(topic, limit)

            return results[:limit]
        except Exception as e:
            print(f"[NewsAdapter] Search failed: {e}")
            return self._ddg_news_fallback(topic, limit)

    def _resolve_gnews_url(self, href: str) -> Optional[str]:
        """Google News uses relative hrefs; make them absolute."""
        if href.startswith("http"):
            return href
        if href.startswith("./"):
            return "https://news.google.com/" + href[2:]
        if href.startswith("/"):
            return "https://news.google.com" + href
        return None

    def _ddg_news_fallback(self, topic: str, limit: int) -> list[tuple[str, str]]:
        """DuckDuckGo HTML search as fallback — returns article links."""
        try:
            url = f"https://html.duckduckgo.com/html/?q={topic.replace(' ', '+')}+news"
            resp = httpx.get(url, headers=self._get_headers(), timeout=self.TIMEOUT)
            soup = BeautifulSoup(resp.text, "html.parser")
            results = []
            for r in soup.find_all("a", {"class": "result__a"}):
                href = r.get("href", "")
                title = r.get_text(strip=True)
                # DDG uses redirect links; extract real URL
                real = re.search(r"uddg=([^&]+)", href)
                if real:
                    from urllib.parse import unquote
                    real_url = unquote(real.group(1))
                    results.append((real_url, title))
                if len(results) >= limit:
                    break
            return results
        except Exception as e:
            print(f"[NewsAdapter] DDG fallback failed: {e}")
            return []

    def _fetch_article(self, client: httpx.Client, url: str) -> Optional[str]:
        """Fetch and extract main text from a news article URL."""
        try:
            #print(f"Fetching: {url}")
            resp = client.get(url, timeout=self.TIMEOUT)
            #print("Final URL:", str(resp.url))
            #print("Status:", resp.status_code)
            soup = BeautifulSoup(resp.text, "html.parser")
            #print("HTML length:", len(resp.text))

            # Remove noise
            for tag in soup(["script", "style", "nav", "header", "footer", "aside", "ads"]):
                tag.decompose()

            # Try common article containers in order
            selectors = [
                "article",
                "[role='main']",
                ".article-body",
                ".article__body",
                ".story-body",
                ".post-content",
                ".entry-content",
                ".content-body",
                "main",
            ]
            for sel in selectors:
                el = soup.select_one(sel)
                if el:
                    text = el.get_text(separator=" ", strip=True)
                    if len(text) > 200:
                        return self._clean_text(text)

            # Fallback: all paragraphs with meaningful length
            paras = [p.get_text(strip=True) for p in soup.find_all("p") if len(p.get_text()) > 60]
            return self._clean_text(" ".join(paras)) if paras else None

        except Exception as e:
            print(f"[NewsAdapter] Article fetch failed ({url[:60]}): {e}")
            return None

    def _clean_text(self, text: str) -> str:
        text = re.sub(r"\s+", " ", text)
        text = re.sub(r"Subscribe.*?newsletter", "", text, flags=re.IGNORECASE)
        return text.strip()

    def health_check(self) -> bool:
        try:
            r = httpx.get("https://news.google.com", timeout=8)
            return r.status_code == 200
        except:
            return False
