"""
agents/subtitle_agent.py — Stage 6

Groups word timings into subtitle lines and prepares rendering data.
Subtitles are burned into the video by the assembly agent.
"""
from utils.models import VoiceOutput, SubtitleOutput, SubtitleLine, SubtitleStyle, WordTiming


class SubtitleAgent:

    # Max words per subtitle line — shorter = more readable on mobile
    WORDS_PER_LINE = 4

    # Vertical position: subtitle band center (1920 frame, positioned at ~72%)
    # This keeps subtitles above the safe area bottom edge but clearly visible
    SUBTITLE_Y = 1380

    def run(self, voice_output: VoiceOutput) -> SubtitleOutput:
        print(f"\n[SubtitleAgent] Building subtitles from {len(voice_output.word_timings)} word timings")

        lines = self._group_into_lines(voice_output.word_timings)

        style = SubtitleStyle(
            font_size=76,
            font_color=(255, 255, 255),
            stroke_color=(0, 0, 0),
            stroke_width=4,
            highlight_color=(255, 220, 0),   # yellow highlight on active word
            bg_opacity=0.0,
        )

        print(f"[SubtitleAgent] ✓ {len(lines)} subtitle lines ready")
        return SubtitleOutput(lines=lines, style=style)

    def _group_into_lines(self, word_timings: list[WordTiming]) -> list[SubtitleLine]:
        """Group words into display lines of WORDS_PER_LINE words each."""
        lines = []
        n = self.WORDS_PER_LINE

        for i in range(0, len(word_timings), n):
            chunk: list[WordTiming] = word_timings[i:i + n]
            if not chunk:
                continue

            lines.append(SubtitleLine(
                words=[w.word for w in chunk],
                word_timings=chunk,
                start_time=chunk[0].start,
                end_time=chunk[-1].start + chunk[-1].duration,
                full_text=" ".join(w.word for w in chunk),
            ))

        return lines
