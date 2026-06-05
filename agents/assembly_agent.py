"""
agents/assembly_agent.py — Stage 7

Assembles all components into a final 1080×1920 MP4:
  scene clips → transitions → voiceover → subtitles → music → export
"""
import os
import re
import time
from pathlib import Path
from typing import Optional

import numpy as np

import config
from utils.models import (
    ScenePlan, VisualBundle, VoiceOutput, SubtitleOutput,
    SubtitleLine, WordTiming, Transition, VideoOutput
)
from agents.effects_engine import EffectsEngine


class AssemblyAgent:

    W   = config.VIDEO_WIDTH    # 1080
    H   = config.VIDEO_HEIGHT   # 1920
    FPS = config.VIDEO_FPS      # 30
    SUBTITLE_Y = 1380           # vertical center of subtitle band

    def run(
        self,
        scene_plan: ScenePlan,
        visual_bundle: VisualBundle,
        voice_output: VoiceOutput,
        subtitle_output: SubtitleOutput,
        output_path: str,
    ) -> VideoOutput:
        from moviepy.editor import (
            AudioFileClip, CompositeAudioClip,
            concatenate_videoclips, CompositeVideoClip
        )

        print(f"\n[AssemblyAgent] Starting assembly of {scene_plan.scene_count} scenes")
        t0 = time.time()

        # ── Step 1: Build per-scene clips with motion effects ─────────────────
        engine = EffectsEngine()
        scene_clips = []

        for scene in scene_plan.scenes:
            asset = visual_bundle.get_asset(scene.scene_number)
            if not asset:
                print(f"  ⚠  No asset for scene {scene.scene_number}, skipping")
                continue

            print(f"  Processing scene {scene.scene_number}/{scene_plan.scene_count}: "
                  f"{scene.emphasis.value} | {asset.source}")

            clip = engine.apply(asset, scene)
            scene_clips.append((clip, scene))

        if not scene_clips:
            raise RuntimeError("No scene clips were produced — cannot assemble video")

        # ── Step 2: Apply transitions ─────────────────────────────────────────
        transitioned = self._apply_transitions(scene_clips)

        # ── Step 3: Concatenate all scenes ────────────────────────────────────
        print("  Concatenating scenes...")
        video = concatenate_videoclips(transitioned, method="compose")

        # ── Step 4: Add voiceover audio ───────────────────────────────────────
        print("  Adding voiceover...")
        voice_audio = AudioFileClip(voice_output.audio_path)

        # Trim audio to video length (or pad silence — trimming is safer)
        if voice_audio.duration > video.duration:
            voice_audio = voice_audio.subclip(0, video.duration)

        audio_tracks = [voice_audio]

        # ── Step 5: Optional background music ────────────────────────────────
        music = self._load_music(scene_plan.background_music_mood, video.duration)
        if music:
            audio_tracks.append(music)
            print(f"  Background music: {scene_plan.background_music_mood}")

        final_audio = CompositeAudioClip(audio_tracks) if len(audio_tracks) > 1 else audio_tracks[0]
        video = video.set_audio(final_audio)

        # ── Step 6: Burn subtitles ────────────────────────────────────────────
        print("  Burning subtitles...")
        subtitle_clips = self._build_subtitle_clips(subtitle_output)
        if subtitle_clips:
            video = CompositeVideoClip([video] + subtitle_clips)

        # ── Step 7: Export ────────────────────────────────────────────────────
        print(f"  Exporting to: {output_path}")
        video.write_videofile(
            output_path,
            fps=self.FPS,
            codec="libx264",
            audio_codec="aac",
            threads=4,
            preset="fast",
            bitrate="4000k",
            logger=None,   # suppress moviepy progress bars (we print our own)
        )

        elapsed = time.time() - t0
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        print(f"\n[AssemblyAgent] ✓ Done in {elapsed:.0f}s — {size_mb:.1f} MB")

        return VideoOutput(
            output_path=output_path,
            duration=video.duration,
            resolution=f"{self.W}x{self.H}",
            file_size_mb=size_mb,
        )

    # ── Transitions ───────────────────────────────────────────────────────────

    def _apply_transitions(self, scene_clips: list) -> list:
        from moviepy.video.fx.all import fadein, fadeout, crossfadein

        result = []
        for i, (clip, scene) in enumerate(scene_clips):
            t = scene.transition_in

            if i == 0:
                # First clip always fades in
                clip = clip.fx(fadein, 0.4)
            elif t == Transition.FADE:
                clip = clip.fx(fadein, 0.5)
            elif t == Transition.CROSS_DISSOLVE:
                clip = clip.fx(crossfadein, 0.4)
            # Transition.CUT: no effect needed

            # Last clip fades out
            if i == len(scene_clips) - 1:
                clip = clip.fx(fadeout, 0.5)

            result.append(clip)

        return result

    # ── Subtitle rendering ────────────────────────────────────────────────────

    def _build_subtitle_clips(self, subtitle_output: SubtitleOutput) -> list:
        """
        Build one ImageClip per word-activation period.
        Each clip shows the full subtitle line with one word highlighted.
        """
        from moviepy.editor import ImageClip

        clips = []
        style = subtitle_output.style

        for line in subtitle_output.lines:
            for word_idx, wt in enumerate(line.word_timings):
                # Render the subtitle frame for this word as active
                frame_arr = self._render_subtitle_frame(line, word_idx, style)
                duration = max(wt.duration, 0.05)  # clip must have non-zero duration

                img_clip = (
                    ImageClip(frame_arr, ismask=False)
                    .set_start(wt.start)
                    .set_duration(duration)
                )
                clips.append(img_clip)

        return clips

    def _render_subtitle_frame(
        self,
        line: SubtitleLine,
        active_idx: int,
        style,
    ) -> np.ndarray:
        """
        Renders a 1080×1920 RGBA frame with the subtitle line.
        The active word gets a yellow highlight box.
        """
        from PIL import Image, ImageDraw, ImageFont

        # Transparent canvas
        canvas = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)

        # Load font — try system fonts, fall back to default
        font = self._load_font(style.font_size)

        # Measure each word width
        word_widths = []
        for w in line.words:
            bbox = draw.textbbox((0, 0), w + " ", font=font)
            word_widths.append(bbox[2] - bbox[0])

        total_w = sum(word_widths)
        x = (self.W - total_w) // 2   # center horizontally
        y = self.SUBTITLE_Y            # fixed vertical position

        for idx, (word, ww) in enumerate(zip(line.words, word_widths)):
            if idx == active_idx:
                # Yellow highlight background
                pad = 6
                draw.rounded_rectangle(
                    [x - pad, y - pad, x + ww + pad, y + style.font_size + pad],
                    radius=6,
                    fill=(*style.highlight_color, 230),
                )
                draw.text(
                    (x, y), word,
                    font=font,
                    fill=(10, 10, 10, 255),
                )
            else:
                # White text with black stroke
                # Stroke: draw text offset in 8 directions
                for dx, dy in [(-1,-1),(1,-1),(-1,1),(1,1),(-2,0),(2,0),(0,-2),(0,2)]:
                    draw.text(
                        (x + dx * style.stroke_width // 2,
                         y + dy * style.stroke_width // 2),
                        word, font=font,
                        fill=(*style.stroke_color, 255),
                    )
                draw.text((x, y), word, font=font, fill=(*style.font_color, 255))

            x += ww  # advance cursor

        return np.array(canvas)

    def _load_font(self, size: int):
        from PIL import ImageFont

        font_paths = [
            # Linux
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
            # macOS
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial Bold.ttf",
            # Windows
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/Arial.ttf",
            # Local assets
            str(config.ASSETS_DIR / "fonts" / "subtitle_font.ttf"),
        ]
        for path in font_paths:
            try:
                return ImageFont.truetype(path, size)
            except (IOError, OSError):
                continue

        # Absolute fallback
        return ImageFont.load_default()

    # ── Background music ──────────────────────────────────────────────────────

    def _load_music(self, mood: str, duration: float):
        from moviepy.editor import AudioFileClip

        # Look for royalty-free music in assets/music/
        music_files = list(config.MUSIC_DIR.glob("*.mp3")) + list(config.MUSIC_DIR.glob("*.ogg"))

        if not music_files:
            return None

        # Try to match mood in filename, else pick first file
        mood_match = [f for f in music_files if mood.lower() in f.stem.lower()]
        chosen = mood_match[0] if mood_match else music_files[0]

        try:
            music = AudioFileClip(str(chosen)).volumex(0.07)  # 7% volume
            if music.duration < duration:
                # Loop the music to fill video duration
                import math
                loops = math.ceil(duration / music.duration)
                from moviepy.editor import concatenate_audioclips
                music = concatenate_audioclips([music] * loops)
            return music.subclip(0, duration)
        except Exception as e:
            print(f"  ⚠  Music load failed: {e}")
            return None
