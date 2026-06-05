#!/usr/bin/env python3
"""
main.py — ANITIN V2 CLI

Usage:
    python main.py
    python main.py --topic "Virat Kohli" --source news
    python main.py --topic "AI" --source youtube --voice en-US-female --no-cache

Pipeline:
    Topic → Research → Script → Scene Plan → Visuals → Voice → Subtitles → Video
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import config
from utils.models import SourceType

from agents.research_agent import ResearchAgent
from agents.script_agent import ScriptAgent
from agents.scene_planner_agent import ScenePlannerAgent
from agents.visual_retrieval_agent import VisualRetrievalAgent
from agents.voice_agent import VoiceAgent
from agents.subtitle_agent import SubtitleAgent
from agents.assembly_agent import AssemblyAgent


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ANITIN V2 — AI short-form video generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --topic "Virat Kohli" --source news
  python main.py --topic "Elon Musk" --source youtube --voice en-US-female
  python main.py --topic "IPL 2025" --source news --no-cache
        """
    )
    parser.add_argument("--topic",    type=str, help="Topic to generate video about")
    parser.add_argument(
        "--source", type=str,
        choices=["news", "youtube"],
        default=None,
        help="Content source (default: choose interactively)"
    )
    parser.add_argument(
        "--voice", type=str,
        choices=list(VoiceAgent.VOICE_OPTIONS.keys()),
        default=None,
        help=f"Voice ID (default: {config.DEFAULT_VOICE})"
    )
    parser.add_argument("--no-cache", action="store_true", help="Bypass research cache")
    parser.add_argument("--output",   type=str, default=None, help="Output file path")
    return parser.parse_args()


def interactive_prompt(args: argparse.Namespace) -> tuple[str, SourceType, str, bool, str]:
    """Collect inputs interactively if not provided via CLI flags."""

    print("\n" + "═" * 55)
    print("  ANITIN V2 — AI Short-Form Video Generator")
    print("═" * 55 + "\n")

    # Topic
    topic = args.topic
    if not topic:
        topic = input("  Topic (e.g. Virat Kohli, AI, IPL): ").strip()
        if not topic:
            print("  No topic entered. Exiting.")
            sys.exit(0)

    # Source
    source_str = args.source
    if not source_str:
        print("\n  Content sources:")
        print("  1. news        — current events & trending articles")
        print("  2. youtube     — audience sentiment & viral reactions")
        choice = input("\n  Choose source [1/2, default=1]: ").strip()
        source_str = "youtube" if choice == "2" else "news"

    source_map = {"news": SourceType.NEWS, "youtube": SourceType.YOUTUBE_SENTIMENT}
    source_type = source_map[source_str]

    # Voice
    voice_id = args.voice
    if not voice_id:
        print("\n  Voice options:")
        voices = list(VoiceAgent.VOICE_OPTIONS.keys())
        for i, v in enumerate(voices, 1):
            marker = " (default)" if v == config.DEFAULT_VOICE.replace("Neural", "").lower() else ""
            print(f"  {i}. {v}{marker}")
        vchoice = input(f"\n  Choose voice [1-{len(voices)}, default=1]: ").strip()
        try:
            idx = int(vchoice) - 1
            voice_id = voices[idx] if 0 <= idx < len(voices) else voices[0]
        except (ValueError, IndexError):
            voice_id = voices[0]

    use_cache = not args.no_cache

    # Output path
    out_path = args.output
    if not out_path:
        slug = topic.lower().replace(" ", "_")[:30]
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = str(config.OUTPUT_DIR / f"{slug}_{ts}.mp4")

    return topic, source_type, voice_id, use_cache, out_path


# ─────────────────────────────────────────────────────────────────────────────
# Pipeline
# ─────────────────────────────────────────────────────────────────────────────

def run_pipeline(
    topic: str,
    source_type: SourceType,
    voice_id: str,
    use_cache: bool,
    output_path: str,
):
    total_start = time.time()

    print(f"\n  Topic  : {topic}")
    print(f"  Source : {source_type.value}")
    print(f"  Voice  : {voice_id}")
    print(f"  Cache  : {'on' if use_cache else 'off'}")
    print(f"  Output : {output_path}\n")

    # ── Stage 1: Research ────────────────────────────────────────────────────
    step("1/7", "Research")
    research = ResearchAgent().run(topic, source_type, use_cache=use_cache)
    if not research.documents:
        print("\n  ⚠  No research collected. Check your internet connection and adapter health.")
        print("  Continuing anyway — LLM will use the topic name only.\n")

    # ── Stage 2: Script ──────────────────────────────────────────────────────
    step("2/7", "Script Generation")
    script = ScriptAgent().run(topic, research)

    # ── Stage 3: Scene Plan ──────────────────────────────────────────────────
    step("3/7", "Scene Planning")
    scene_plan = ScenePlannerAgent().run(script)

    # ── Stage 4: Visuals ─────────────────────────────────────────────────────
    step("4/7", "Visual Retrieval")
    visual_bundle = VisualRetrievalAgent().run(scene_plan)

    # ── Stage 5: Voiceover ───────────────────────────────────────────────────
    step("5/7", "Voice Generation")
    voice_output = VoiceAgent().run(script, voice_id=voice_id)

    # ── Stage 6: Subtitles ───────────────────────────────────────────────────
    step("6/7", "Subtitle Generation")
    subtitle_output = SubtitleAgent().run(voice_output)

    # ── Stage 7: Assembly ────────────────────────────────────────────────────
    step("7/7", "Video Assembly")
    result = AssemblyAgent().run(
        scene_plan=scene_plan,
        visual_bundle=visual_bundle,
        voice_output=voice_output,
        subtitle_output=subtitle_output,
        output_path=output_path,
    )

    # ── Done ──────────────────────────────────────────────────────────────────
    elapsed = time.time() - total_start
    print("\n" + "═" * 55)
    print("  ✅  VIDEO GENERATED SUCCESSFULLY")
    print("═" * 55)
    print(f"  File     : {result.output_path}")
    print(f"  Duration : {result.duration:.1f}s")
    print(f"  Size     : {result.file_size_mb:.1f} MB")
    print(f"  Time     : {elapsed:.0f}s total")
    print("═" * 55 + "\n")

    return result


def step(label: str, name: str):
    print(f"\n  ── Step {label}: {name} {'─' * (35 - len(name))}")


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Validate config on startup
    config.validate()

    args = parse_args()
    topic, source_type, voice_id, use_cache, output_path = interactive_prompt(args)

    try:
        run_pipeline(topic, source_type, voice_id, use_cache, output_path)
    except KeyboardInterrupt:
        print("\n\n  Cancelled by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\n  ❌  Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
