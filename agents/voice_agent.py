"""
agents/voice_agent.py — Stage 5

Generates voiceover audio and word-level timing data.
Primary: edge-tts (free, natural, has word boundary events)
Fallback: gTTS (free, slightly robotic, no word timing)
"""
import asyncio
import re
from pathlib import Path
from typing import Optional

import config
from utils.models import ScriptOutput, VoiceOutput, WordTiming


class VoiceAgent:

    VOICE_OPTIONS = {
        "en-US-male":   "en-US-ChristopherNeural",
        "en-US-female": "en-US-JennyNeural",
        "en-IN-male":   "en-IN-PrabhatNeural",
        "en-IN-female": "en-IN-NeerjaNeural",
        "en-GB-male":   "en-GB-RyanNeural",
        "en-GB-female": "en-GB-SoniaNeural",
    }

    def run(self, script: ScriptOutput, voice_id: Optional[str] = None) -> VoiceOutput:
        print(f"\n[VoiceAgent] Generating voiceover for {script.word_count} words")

        voice_name = self.VOICE_OPTIONS.get(voice_id or config.DEFAULT_VOICE, config.DEFAULT_VOICE)
        out_path = config.TEMP_DIR / "voiceover.mp3"

        try:
            word_timings = asyncio.run(self._edge_tts(script.script, voice_name, out_path))
            engine = "edge-tts"
            print(f"[VoiceAgent] ✓ edge-tts complete, {len(word_timings)} word timings")
        except Exception as e:
            print(f"[VoiceAgent] edge-tts failed ({e}), falling back to gTTS")
            word_timings = self._gtts(script.script, out_path)
            engine = "gtts"
            print(f"[VoiceAgent] ✓ gTTS complete (estimated timings)")

        total_dur = sum(w.duration for w in word_timings) if word_timings else script.estimated_duration

        return VoiceOutput(
            audio_path=str(out_path),
            word_timings=word_timings,
            total_duration=total_dur,
        )

    # ── edge-tts ──────────────────────────────────────────────────────────────

    async def _edge_tts(self, text: str, voice: str, out_path: Path) -> list[WordTiming]:
        import edge_tts

        communicate = edge_tts.Communicate(text, voice, rate="+5%")
        audio_chunks = []
        timings = []

        async for chunk in communicate.stream():
            #print(chunk["type"]) (was using this for debugging)
            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                timings.append(WordTiming(
                    word=chunk["text"],
                    start=chunk["offset"] / 10_000_000,  # convert to seconds
                    duration=chunk["duration"] / 10_000_000,
                ))

        with open(out_path, "wb") as f:
            for chunk in audio_chunks:
                f.write(chunk)
        if not timings:
            print("[VoiceAgent] No word boundaries found, using estimated timings")
            return self._gtts(text, out_path)
        return timings

    # ── gTTS fallback ─────────────────────────────────────────────────────────

    def _gtts(self, text: str, out_path: Path) -> list[WordTiming]:
        from gtts import gTTS

        tts = gTTS(text=text, lang="en", slow=False)
        tts.save(str(out_path))

        # Estimate timings: no real word boundaries from gTTS
        # We build approximate timings at 2.5 words/second
        words = text.split()
        timings = []
        t = 0.0
        for word in words:
            # Longer words take slightly more time
            dur = 0.35 + 0.02 * max(0, len(word) - 4)
            timings.append(WordTiming(word=word, start=t, duration=dur))
            t += dur

        return timings
