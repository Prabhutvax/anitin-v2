"""
agents/visual_retrieval_agent.py — Stage 4

Fetches one visual asset per scene.
Priority chain: Pexels → Pixabay → Fallback color frame.
Caches everything — never re-downloads the same prompt twice.
"""
import time
import random
from pathlib import Path
from typing import Optional

import httpx

import config
from utils.models import Scene, ScenePlan, VisualAsset, VisualBundle, VisualType
import utils.cache as cache


class VisualRetrievalAgent:

    TIMEOUT = 20
    PEXELS_IMG   = "https://api.pexels.com/v1/search"
    PEXELS_VID   = "https://api.pexels.com/videos/search"
    PIXABAY_IMG  = "https://pixabay.com/api/"
    PIXABAY_VID  = "https://pixabay.com/api/videos/"

    def run(self, scene_plan: ScenePlan) -> VisualBundle:
        print(f"\n[VisualRetrievalAgent] Fetching visuals for {scene_plan.scene_count} scenes")
        assets = []

        for scene in scene_plan.scenes:
            print(f"  Scene {scene.scene_number}/{scene_plan.scene_count}: {scene.visual_prompt[:50]}")
            asset = self._fetch_for_scene(scene)
            assets.append(asset)
            time.sleep(random.uniform(0.3, 0.8))  # gentle rate limiting

        print(f"[VisualRetrievalAgent] ✓ All scenes have visuals")
        return VisualBundle(scene_count=scene_plan.scene_count, assets=assets)

    # ── Main fetch logic ──────────────────────────────────────────────────────

    def _fetch_for_scene(self, scene: Scene) -> VisualAsset:
        # 1. Check cache
        cached_path = cache.get_cached_visual_path(scene.visual_prompt)
        if cached_path:
            ext = Path(cached_path).suffix.lstrip(".")
            vtype = VisualType.VIDEO_CLIP if ext == "mp4" else VisualType.IMAGE
            return VisualAsset(
                scene_number=scene.scene_number,
                local_path=cached_path,
                asset_type=vtype,
                width=1080, height=1920,
                source="cache",
                duration_needed=scene.duration_seconds,
            )

        # Build ordered list of queries (primary + fallbacks)
        queries = [scene.visual_prompt] + scene.search_keywords

        # 2. Try fetchers in priority order
        for query in queries:
            asset = self._try_all_sources(scene, query)
            if asset:
                return asset

        # 3. Absolute fallback: generate a color frame
        print(f"    → Using color fallback for scene {scene.scene_number}")
        return self._generate_fallback(scene)

    def _try_all_sources(self, scene: Scene, query: str) -> Optional[VisualAsset]:
        """Try Pexels then Pixabay for a given query string."""
        fetchers = []

        if scene.visual_type == VisualType.VIDEO_CLIP:
            fetchers = [self._pexels_video, self._pixabay_video, self._pexels_image, self._pixabay_image]
        else:
            fetchers = [self._pexels_image, self._pixabay_image, self._pexels_video]

        for fn in fetchers:
            try:
                asset = fn(scene, query)
                if asset:
                    print(f"    ✓ {asset.source} [{asset.asset_type.value}]")
                    return asset
            except Exception as e:
                print(f"    ✗ {fn.__name__} failed: {e}")

        return None

    # ── Pexels ────────────────────────────────────────────────────────────────

    def _pexels_image(self, scene: Scene, query: str) -> Optional[VisualAsset]:
        if not config.PEXELS_API_KEY:
            return None

        resp = httpx.get(
            self.PEXELS_IMG,
            headers={"Authorization": config.PEXELS_API_KEY},
            params={"query": query, "per_page": 5, "orientation": "portrait"},
            timeout=self.TIMEOUT,
        )
        data = resp.json()
        photos = data.get("photos", [])
        if not photos:
            return None

        photo = photos[0]
        url = photo["src"].get("large2x") or photo["src"].get("large")
        ext = "jpg"
        dest = cache.get_visual_cache_path(scene.visual_prompt, ext)
        self._download(url, dest)

        return VisualAsset(
            scene_number=scene.scene_number,
            local_path=str(dest),
            asset_type=VisualType.IMAGE,
            width=photo.get("width", 1080),
            height=photo.get("height", 1920),
            source="pexels",
            duration_needed=scene.duration_seconds,
        )

    def _pexels_video(self, scene: Scene, query: str) -> Optional[VisualAsset]:
        if not config.PEXELS_API_KEY:
            return None

        resp = httpx.get(
            self.PEXELS_VID,
            headers={"Authorization": config.PEXELS_API_KEY},
            params={"query": query, "per_page": 5, "orientation": "portrait", "min_duration": 5},
            timeout=self.TIMEOUT,
        )
        data = resp.json()
        videos = data.get("videos", [])
        if not videos:
            return None

        video = videos[0]
        files = video.get("video_files", [])
        # Prefer HD portrait files
        portrait = [f for f in files if f.get("height", 0) >= f.get("width", 1) and f.get("height", 0) >= 720]
        chosen = (portrait or files)
        if not chosen:
            return None

        # Sort by resolution descending, pick best
        chosen = sorted(chosen, key=lambda f: f.get("height", 0), reverse=True)[0]
        dest = cache.get_visual_cache_path(scene.visual_prompt, "mp4")
        self._download(chosen["link"], dest)

        return VisualAsset(
            scene_number=scene.scene_number,
            local_path=str(dest),
            asset_type=VisualType.VIDEO_CLIP,
            width=chosen.get("width", 1080),
            height=chosen.get("height", 1920),
            source="pexels_video",
            duration_needed=scene.duration_seconds,
        )

    # ── Pixabay ───────────────────────────────────────────────────────────────

    def _pixabay_image(self, scene: Scene, query: str) -> Optional[VisualAsset]:
        if not config.PIXABAY_API_KEY:
            return None

        resp = httpx.get(
            self.PIXABAY_IMG,
            params={
                "key": config.PIXABAY_API_KEY,
                "q": query,
                "image_type": "photo",
                "orientation": "vertical",
                "per_page": 5,
                "safesearch": "true",
            },
            timeout=self.TIMEOUT,
        )
        data = resp.json()
        hits = data.get("hits", [])
        if not hits:
            return None

        hit = hits[0]
        url = hit.get("largeImageURL") or hit.get("webformatURL")
        ext = "jpg"
        dest = cache.get_visual_cache_path(scene.visual_prompt, ext)
        self._download(url, dest)

        return VisualAsset(
            scene_number=scene.scene_number,
            local_path=str(dest),
            asset_type=VisualType.IMAGE,
            width=hit.get("imageWidth", 1080),
            height=hit.get("imageHeight", 1920),
            source="pixabay",
            duration_needed=scene.duration_seconds,
        )

    def _pixabay_video(self, scene: Scene, query: str) -> Optional[VisualAsset]:
        if not config.PIXABAY_API_KEY:
            return None

        resp = httpx.get(
            self.PIXABAY_VID,
            params={
                "key": config.PIXABAY_API_KEY,
                "q": query,
                "video_type": "film",
                "per_page": 5,
            },
            timeout=self.TIMEOUT,
        )
        data = resp.json()
        hits = data.get("hits", [])
        if not hits:
            return None

        hit = hits[0]
        # Pixabay video sizes: large > medium > small
        videos = hit.get("videos", {})
        for size in ("large", "medium", "small"):
            v = videos.get(size)
            if v and v.get("url"):
                dest = cache.get_visual_cache_path(scene.visual_prompt, "mp4")
                self._download(v["url"], dest)
                return VisualAsset(
                    scene_number=scene.scene_number,
                    local_path=str(dest),
                    asset_type=VisualType.VIDEO_CLIP,
                    width=v.get("width", 1280),
                    height=v.get("height", 720),
                    source="pixabay_video",
                    duration_needed=scene.duration_seconds,
                )
        return None

    # ── Fallback ──────────────────────────────────────────────────────────────

    def _generate_fallback(self, scene: Scene) -> VisualAsset:
        """
        Creates a solid gradient image as an absolute last resort.
        The video effect engine will animate it with Ken Burns / zoom,
        so it won't look like a static colored block.
        """
        from PIL import Image, ImageDraw, ImageFilter

        tone_colors = {
            "exciting":  [(255, 120, 50),  (200, 40, 80)],
            "dramatic":  [(40,  40, 100),  (10, 10, 60)],
            "calm":      [(80,  160, 220), (40, 100, 180)],
            "inspiring": [(255, 190, 50),  (220, 130, 20)],
            "intense":   [(180, 20,  20),  (100, 10, 10)],
            "humorous":  [(80,  200, 120), (40, 160, 80)],
        }
        top_c, bot_c = tone_colors.get(scene.emotional_tone, [(80, 80, 120), (40, 40, 80)])

        img = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(img)
        for y in range(1920):
            t = y / 1920
            r = int(top_c[0] + t * (bot_c[0] - top_c[0]))
            g = int(top_c[1] + t * (bot_c[1] - top_c[1]))
            b = int(top_c[2] + t * (bot_c[2] - top_c[2]))
            draw.line([(0, y), (1080, y)], fill=(r, g, b))

        img = img.filter(ImageFilter.GaussianBlur(radius=3))

        dest = cache.get_visual_cache_path(scene.visual_prompt, "jpg")
        img.save(str(dest), quality=90)

        return VisualAsset(
            scene_number=scene.scene_number,
            local_path=str(dest),
            asset_type=VisualType.IMAGE,
            width=1080, height=1920,
            source="fallback",
            duration_needed=scene.duration_seconds,
        )

    # ── Utility ───────────────────────────────────────────────────────────────

    def _download(self, url: str, dest: Path) -> None:
        with httpx.stream("GET", url, timeout=60, follow_redirects=True) as resp:
            resp.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in resp.iter_bytes(8192):
                    f.write(chunk)
