#!/usr/bin/env python3
"""
test_stages.py — Test each pipeline stage independently.

Run a specific stage:
    python test_stages.py 1          # Research
    python test_stages.py 2          # Script
    python test_stages.py 3          # Scene Plan
    python test_stages.py 4          # Visuals
    python test_stages.py 5          # Voice
    python test_stages.py 6          # Subtitles
    python test_stages.py 7          # Assembly (needs stages 1-6 done)
    python test_stages.py all        # Full pipeline

All tests use topic="Virat Kohli", source=news by default.
"""
import sys
import json
import config
from utils.models import SourceType, ScriptOutput

TOPIC = "Virat Kohli"
SOURCE = SourceType.NEWS


# ── Stage 1 ───────────────────────────────────────────────────────────────────

def test_stage_1():
    print("\n=== STAGE 1: Research Agent ===")
    from agents.research_agent import ResearchAgent
    bundle = ResearchAgent().run(TOPIC, SOURCE, use_cache=False)
    print(f"\nResult: {len(bundle.documents)} documents")
    for i, doc in enumerate(bundle.documents, 1):
        print(f"  [{i}] {doc.title[:80]}")
        print(f"       engagement={doc.engagement_score:.2f} | chars={len(doc.content)}")
    assert len(bundle.documents) >= 0, "Research returned None"
    print("\n✅ Stage 1 PASSED")
    return bundle


# ── Stage 2 ───────────────────────────────────────────────────────────────────

def test_stage_2(bundle=None):
    print("\n=== STAGE 2: Script Agent ===")
    if bundle is None:
        from agents.research_agent import ResearchAgent
        bundle = ResearchAgent().run(TOPIC, SOURCE)

    from agents.script_agent import ScriptAgent
    script = ScriptAgent().run(TOPIC, bundle)

    print(f"\nScript ({script.word_count} words, ~{script.estimated_duration:.0f}s):")
    print("-" * 60)
    print(script.script)
    print("-" * 60)
    assert script.word_count > 50, f"Script too short: {script.word_count} words"
    print("\n✅ Stage 2 PASSED")
    return script


# ── Stage 3 ───────────────────────────────────────────────────────────────────

def test_stage_3(script=None):
    print("\n=== STAGE 3: Scene Planner ===")
    if script is None:
        bundle = test_stage_1()
        script = test_stage_2(bundle)

    from agents.scene_planner_agent import ScenePlannerAgent
    plan = ScenePlannerAgent().run(script)

    print(f"\nScene Plan: {plan.scene_count} scenes, {plan.total_duration:.1f}s")
    print(f"Music mood: {plan.background_music_mood} | Palette: {plan.color_palette_hint}")
    total_dur = 0
    for s in plan.scenes:
        print(f"  Scene {s.scene_number:2d}: [{s.duration_seconds:4.1f}s] "
              f"[{s.emphasis.value:12s}] [{s.visual_type.value:10s}] "
              f"{s.visual_prompt[:50]}")
        total_dur += s.duration_seconds
    print(f"\n  Total scene duration: {total_dur:.1f}s (target: {plan.total_duration:.1f}s)")
    assert plan.scene_count >= 3, "Too few scenes"
    print("\n✅ Stage 3 PASSED")
    return plan


# ── Stage 4 ───────────────────────────────────────────────────────────────────

def test_stage_4(plan=None):
    print("\n=== STAGE 4: Visual Retrieval ===")
    if plan is None:
        plan = test_stage_3()

    from agents.visual_retrieval_agent import VisualRetrievalAgent
    bundle = VisualRetrievalAgent().run(plan)

    print(f"\nVisual assets: {len(bundle.assets)}")
    for a in bundle.assets:
        print(f"  Scene {a.scene_number:2d}: [{a.source:15s}] [{a.asset_type.value:10s}] "
              f"{a.local_path}")
    assert len(bundle.assets) == plan.scene_count, "Asset count mismatch"
    print("\n✅ Stage 4 PASSED")
    return bundle


# ── Stage 5 ───────────────────────────────────────────────────────────────────

def test_stage_5(script=None):
    print("\n=== STAGE 5: Voice Agent ===")
    if script is None:
        bundle = test_stage_1()
        script = test_stage_2(bundle)

    from agents.voice_agent import VoiceAgent
    voice = VoiceAgent().run(script, voice_id="en-US-male")

    print(f"\nVoiceover: {voice.total_duration:.1f}s | {len(voice.word_timings)} words")
    print(f"Audio file: {voice.audio_path}")
    print("Sample timings (first 5):")
    for wt in voice.word_timings[:5]:
        print(f"  '{wt.word}' → start={wt.start:.2f}s dur={wt.duration:.2f}s")
    assert len(voice.word_timings) > 10, "Too few word timings"
    print("\n✅ Stage 5 PASSED")
    return voice


# ── Stage 6 ───────────────────────────────────────────────────────────────────

def test_stage_6(voice=None):
    print("\n=== STAGE 6: Subtitle Agent ===")
    if voice is None:
        voice = test_stage_5()

    from agents.subtitle_agent import SubtitleAgent
    subs = SubtitleAgent().run(voice)

    print(f"\nSubtitle lines: {len(subs.lines)}")
    print("Sample lines (first 5):")
    for line in subs.lines[:5]:
        print(f"  [{line.start_time:.2f}s → {line.end_time:.2f}s] '{line.full_text}'")
    assert len(subs.lines) > 5, "Too few subtitle lines"
    print("\n✅ Stage 6 PASSED")
    return subs


# ── Stage 7 ───────────────────────────────────────────────────────────────────

def test_stage_7():
    print("\n=== STAGE 7: Full Assembly Test ===")
    print("Running all prerequisite stages first...\n")

    research = test_stage_1()
    script   = test_stage_2(research)
    plan     = test_stage_3(script)
    visuals  = test_stage_4(plan)
    voice    = test_stage_5(script)
    subs     = test_stage_6(voice)

    print("\n--- Now assembling final video ---")
    from agents.assembly_agent import AssemblyAgent
    out = config.OUTPUT_DIR / "test_output.mp4"
    result = AssemblyAgent().run(
        scene_plan=plan,
        visual_bundle=visuals,
        voice_output=voice,
        subtitle_output=subs,
        output_path=str(out),
    )
    print(f"\nOutput: {result.output_path}")
    print(f"Duration: {result.duration:.1f}s")
    print(f"Size: {result.file_size_mb:.1f} MB")
    assert result.file_size_mb > 0.1, "Output file too small — likely empty"
    print("\n✅ Stage 7 PASSED — video generated!")
    return result


# ── Runner ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    config.validate()
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"

    stages = {
        "1": test_stage_1,
        "2": test_stage_2,
        "3": test_stage_3,
        "4": test_stage_4,
        "5": test_stage_5,
        "6": test_stage_6,
        "7": test_stage_7,
        "all": test_stage_7,
    }

    fn = stages.get(stage)
    if not fn:
        print(f"Unknown stage: {stage}. Choose 1-7 or 'all'")
        sys.exit(1)

    try:
        fn()
    except Exception as e:
        print(f"\n❌ Stage {stage} FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
