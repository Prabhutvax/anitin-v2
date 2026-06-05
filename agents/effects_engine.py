"""
agents/effects_engine.py

Applies motion effects to still images so they feel like video footage.
Called by the assembly agent for each scene clip.
"""
import numpy as np
from pathlib import Path
from typing import Optional

from utils.models import Scene, VisualAsset, Emphasis, VisualType
import config


class EffectsEngine:

    W = config.VIDEO_WIDTH    # 1080
    H = config.VIDEO_HEIGHT   # 1920
    FPS = config.VIDEO_FPS    # 30

    def apply(self, asset: VisualAsset, scene: Scene):
        """
        Returns a MoviePy VideoClip for the given asset + scene.
        Import moviepy here (not at module level) to keep startup fast.
        """
        from moviepy.editor import ImageClip, VideoFileClip

        if asset.asset_type == VisualType.VIDEO_CLIP:
            return self._process_video(asset, scene)
        else:
            return self._process_image(asset, scene)

    # ── Image processing ──────────────────────────────────────────────────────

    def _process_image(self, asset: VisualAsset, scene: Scene):
        from moviepy.editor import ImageClip

        clip = (
            ImageClip(asset.local_path)
            .set_duration(scene.duration_seconds)
        )
        clip = self._fit_to_frame(clip)

        effect_map = {
            Emphasis.ZOOM_IN:   self._zoom_in,
            Emphasis.ZOOM_OUT:  self._zoom_out,
            Emphasis.PAN_LEFT:  self._pan_left,
            Emphasis.PAN_RIGHT: self._pan_right,
            Emphasis.KEN_BURNS: self._ken_burns,
            Emphasis.STATIC:    lambda c, s: c,
        }
        fn = effect_map.get(scene.emphasis, lambda c, s: c)
        return fn(clip, scene)

    def _fit_to_frame(self, clip):
        """
        Scale and center-crop to exactly W×H (1080×1920).
        Adds 15% extra on each side so Ken Burns / zoom has room to move.
        """
        from moviepy.editor import ImageClip
        from PIL import Image as PILImage
        import numpy as np

        # Load PIL image for resize
        img = PILImage.open(clip.filename).convert("RGB")
        w, h = img.size

        # Scale to fill the target frame with 15% overflow margin
        scale_w = (self.W * 1.15) / w
        scale_h = (self.H * 1.15) / h
        scale = max(scale_w, scale_h)

        new_w = int(w * scale)
        new_h = int(h * scale)
        img = img.resize((new_w, new_h), PILImage.LANCZOS)

        # Center crop to W×H
        x0 = (new_w - self.W) // 2
        y0 = (new_h - self.H) // 2
        img = img.crop((x0, y0, x0 + self.W, y0 + self.H))

        arr = np.array(img)
        duration = clip.duration

        # Return as new ImageClip from numpy array
        from moviepy.editor import ImageClip as IC
        return IC(arr).set_duration(duration)

    # ── Motion effects ────────────────────────────────────────────────────────

    def _zoom_in(self, clip, scene: Scene):
        """Slow zoom from 1.0× to 1.12×."""
        return self._make_zoom_clip(clip, zoom_start=1.0, zoom_end=1.12)

    def _zoom_out(self, clip, scene: Scene):
        """Slow zoom from 1.12× back to 1.0×."""
        return self._make_zoom_clip(clip, zoom_start=1.12, zoom_end=1.0)

    def _pan_left(self, clip, scene: Scene):
        """Pan from right-of-center to left-of-center."""
        return self._make_pan_clip(clip, x_start=0.08, x_end=-0.08)

    def _pan_right(self, clip, scene: Scene):
        """Pan from left-of-center to right-of-center."""
        return self._make_pan_clip(clip, x_start=-0.08, x_end=0.08)

    def _ken_burns(self, clip, scene: Scene):
        """Simultaneous zoom in + pan — the classic Ken Burns effect."""
        return self._make_zoom_pan_clip(clip, zoom_start=1.0, zoom_end=1.15, x_drift=0.06)

    def _make_zoom_clip(self, clip, zoom_start: float, zoom_end: float):
        from moviepy.editor import VideoClip
        from PIL import Image as PILImage

        arr = clip.get_frame(0)   # base frame (H×W×3 numpy)
        h, w = arr.shape[:2]
        dur = clip.duration

        def make_frame(t):
            progress = t / dur if dur > 0 else 0
            zoom = zoom_start + progress * (zoom_end - zoom_start)
            return self._apply_zoom(arr, zoom, w, h)

        return VideoClip(make_frame, duration=dur).set_fps(self.FPS)

    def _make_pan_clip(self, clip, x_start: float, x_end: float):
        from moviepy.editor import VideoClip

        arr = clip.get_frame(0)
        h, w = arr.shape[:2]
        dur = clip.duration

        def make_frame(t):
            progress = t / dur if dur > 0 else 0
            pan_x = x_start + progress * (x_end - x_start)
            return self._apply_pan(arr, pan_x, w, h)

        return VideoClip(make_frame, duration=dur).set_fps(self.FPS)

    def _make_zoom_pan_clip(self, clip, zoom_start: float, zoom_end: float, x_drift: float):
        from moviepy.editor import VideoClip

        arr = clip.get_frame(0)
        h, w = arr.shape[:2]
        dur = clip.duration

        def make_frame(t):
            progress = t / dur if dur > 0 else 0
            zoom = zoom_start + progress * (zoom_end - zoom_start)
            pan_x = x_drift * progress
            # Zoom then pan
            zoomed = self._apply_zoom(arr, zoom, w, h)
            return self._apply_pan(zoomed, pan_x, zoomed.shape[1], zoomed.shape[0])

        return VideoClip(make_frame, duration=dur).set_fps(self.FPS)

    # ── Pixel operations ──────────────────────────────────────────────────────

    def _apply_zoom(self, arr: np.ndarray, zoom: float, w: int, h: int) -> np.ndarray:
        from PIL import Image as PILImage
        img = PILImage.fromarray(arr)
        new_w = int(w * zoom)
        new_h = int(h * zoom)
        img = img.resize((new_w, new_h), PILImage.BILINEAR)
        x0 = (new_w - w) // 2
        y0 = (new_h - h) // 2
        img = img.crop((x0, y0, x0 + w, y0 + h))
        return np.array(img)

    def _apply_pan(self, arr: np.ndarray, pan_frac: float, w: int, h: int) -> np.ndarray:
        """pan_frac: fraction of width to shift (positive = shift right content from left)."""
        from PIL import Image as PILImage
        img = PILImage.fromarray(arr)
        shift = int(pan_frac * w)
        # Expand canvas, shift, crop back
        new_w = w + abs(shift)
        canvas = PILImage.new("RGB", (new_w, h), (0, 0, 0))
        paste_x = max(0, shift)
        canvas.paste(img, (paste_x, 0))
        crop_x = max(0, -shift)
        cropped = canvas.crop((crop_x, 0, crop_x + w, h))
        return np.array(cropped)

    # ── Video clip processing ─────────────────────────────────────────────────

    def _process_video(self, asset: VisualAsset, scene: Scene):
        from moviepy.editor import VideoFileClip, concatenate_videoclips

        clip = VideoFileClip(asset.local_path, audio=False)

        # Trim or loop to match scene duration
        needed = scene.duration_seconds
        if clip.duration >= needed:
            clip = clip.subclip(0, needed)
        else:
            loops = int(np.ceil(needed / clip.duration))
            clip = concatenate_videoclips([clip] * loops).subclip(0, needed)

        # Resize to fill 1080×1920
        clip = self._resize_video_clip(clip)
        return clip

    def _resize_video_clip(self, clip):
        """Scale and center-crop a video clip to W×H."""
        from moviepy.editor import VideoClip

        cw, ch = clip.size
        scale_w = self.W / cw
        scale_h = self.H / ch
        scale = max(scale_w, scale_h)

        new_w = int(cw * scale)
        new_h = int(ch * scale)

        resized = clip.resize((new_w, new_h))

        x0 = (new_w - self.W) // 2
        y0 = (new_h - self.H) // 2
        return resized.crop(x1=x0, y1=y0, x2=x0 + self.W, y2=y0 + self.H)
