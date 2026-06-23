"""
agents/voice_agent.py — Stage 5

Generates voiceover audio and word-level timing data.
Primary: edge-tts (free, natural)
Fallback: estimated timings if word boundaries are unavailable
"""
import asyncio
from pathlib import Path
from typing import Optional

import config
from utils.models import ScriptOutput, VoiceOutput, WordTiming


class VoiceAgent:

    VOICE_OPTIONS = {
        "en-US-male": "en-US-ChristopherNeural",
        "en-US-female": "en-US-JennyNeural",
        "en-IN-male": "en-IN-PrabhatNeural",
        "en-IN-female": "en-IN-NeerjaNeural",
        "en-GB-male": "en-GB-RyanNeural",
        "en-GB-female": "en-GB-SoniaNeural",
    }

    def run(self, script: ScriptOutput, voice_id: Optional[str] = None) -> VoiceOutput:
        print(f"\n[VoiceAgent] Generating voiceover for {script.word_count} words")

        voice_name = self.VOICE_OPTIONS.get(
            voice_id or config.DEFAULT_VOICE,
            config.DEFAULT_VOICE
        )

        out_path = config.TEMP_DIR / "voiceover.mp3"

        try:
            word_timings = asyncio.run(
                self._edge_tts(script.script, voice_name, out_path)
            )

            print(
                f"[VoiceAgent] ✓ edge-tts complete, "
                f"{len(word_timings)} word timings"
            )

        except Exception as e:
            print(f"[VoiceAgent] edge-tts failed ({e}), using estimated timings")

            word_timings = self._estimate_timings(script.script)

            try:
                import edge_tts

                async def save_audio():
                    communicate = edge_tts.Communicate(
                        script.script,
                        voice_name,
                        rate="+5%"
                    )
                    await communicate.save(str(out_path))

                asyncio.run(save_audio())

            except Exception:
                pass

        total_dur = (
            sum(w.duration for w in word_timings)
            if word_timings
            else script.estimated_duration
        )

        return VoiceOutput(
            audio_path=str(out_path),
            word_timings=word_timings,
            total_duration=total_dur,
        )

    async def _edge_tts(
        self,
        text: str,
        voice: str,
        out_path: Path
    ) -> list[WordTiming]:

        import edge_tts

        communicate = edge_tts.Communicate(
            text,
            voice,
            rate="+5%"
        )

        audio_chunks = []
        timings = []

        async for chunk in communicate.stream():

            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])

            elif chunk["type"] == "WordBoundary":
                timings.append(
                    WordTiming(
                        word=chunk.get("text", ""),
                        start=chunk.get("offset", 0) / 10_000_000,
                        duration=chunk.get("duration", 0) / 10_000_000,
                    )
                )

        with open(out_path, "wb") as f:
            for chunk in audio_chunks:
                f.write(chunk)

        if timings:
            return timings

        print(
            "[VoiceAgent] No WordBoundary events received. "
            "Using estimated timings."
        )

        return self._estimate_timings(text)

    def _estimate_timings(self, text: str) -> list[WordTiming]:
        words = text.split()

        timings = []
        t = 0.0

        for word in words:
            dur = 0.35 + 0.02 * max(0, len(word) - 4)

            timings.append(
                WordTiming(
                    word=word,
                    start=t,
                    duration=dur,
                )
            )

            t += dur

        return timings