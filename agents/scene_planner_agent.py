"""
agents/scene_planner_agent.py — Stage 3  ★ Core IP

Transforms a flat script into a structured, shot-by-shot production plan.
This is what makes ANITIN videos feel directed rather than randomly assembled.
"""
import json
from utils.models import (
    ScriptOutput, ScenePlan, Scene,
    Emphasis, Transition, VisualType
)
from utils.llm import call_llm_json


SYSTEM_PROMPT = """You are a professional short-form video director and cinematographer.

Given a video script, produce a precise JSON scene plan that will guide an automated video editor.

SCENE PLANNING RULES:
1. Split the script into 6–10 scenes (each scene = 1–3 sentences)
2. First scene MUST use zoom_in or ken_burns — hook the viewer immediately
3. Last scene MUST use transition_in: "fade" — clean ending
4. Vary camera movement: never use the same emphasis 3 times in a row
5. 70% of scenes should be visual_type: "image", 30% "video_clip"
6. visual_prompt MUST be specific and searchable on a stock photo site:
   - GOOD: "cricket player batting stadium crowd cheering"
   - BAD: "exciting moment" or "success"
7. search_keywords are 3 backup queries if the primary prompt fails
8. emotional_tone must match the script segment (exciting/dramatic/calm/inspiring/intense/humorous)
9. duration_seconds must sum to within 5 seconds of total_duration
10. subtitle_style: use "highlight" for key moments, "bold" for emphasis, "normal" elsewhere

Return ONLY STRICT VALID JSON.

Rules:
- Every string value MUST be enclosed in double quotes.
- Do not use comments.
- Do not omit quotes around text fields.
- Output must be directly parseable by Python json.loads().
- No markdown fences.
- No explanations.
- No text before or after the JSON."""


USER_PROMPT_TEMPLATE = """Topic: {topic}
Estimated total duration: {duration:.1f} seconds
Source mode: {source_type}

Script:
{script}

Produce the scene plan JSON with EXACTLY this structure:
{{
  "topic": "{topic}",
  "total_duration": {duration:.1f},
  "background_music_mood": "<upbeat|dramatic|calm|inspiring|tense>",
  "color_palette_hint": "<warm|cool|vibrant|dark|neutral>",
  "scenes": [
    {{
      "scene_number": 1,
      "script_segment": "<exact sentence(s) from script for this scene>",
      "duration_seconds": <float — how long this scene plays>,
      "visual_prompt": "<specific 5-8 word searchable description>",
      "visual_type": "<image|video_clip>",
      "emphasis": "<zoom_in|zoom_out|pan_left|pan_right|static|ken_burns>",
      "transition_in": "<cut|fade|cross_dissolve>",
      "subtitle_style": "<bold|highlight|normal>",
      "emotional_tone": "<exciting|dramatic|calm|inspiring|intense|humorous>",
      "search_keywords": ["keyword1", "keyword2", "keyword3"]
    }}
  ]
}}"""


class ScenePlannerAgent:

    def run(self, script: ScriptOutput) -> ScenePlan:
        print(f"\n[ScenePlannerAgent] Planning {script.estimated_duration:.0f}s video for: {script.topic}")

        prompt = USER_PROMPT_TEMPLATE.format(
            topic=script.topic,
            duration=script.estimated_duration,
            source_type=script.source_type.value,
            script=script.script,
        )

        data = call_llm_json(
            SYSTEM_PROMPT,
            prompt,
            max_tokens=2500
        )
        plan = self._parse(data, script)


        print(f"[ScenePlannerAgent] ✓ {plan.scene_count} scenes planned, total {plan.total_duration:.1f}s")
        for s in plan.scenes:
            print(f"  Scene {s.scene_number}: [{s.emphasis.value:12s}] [{s.visual_type.value:10s}] {s.visual_prompt[:50]}")

        return plan

    # ── Parsing & validation ─────────────────────────────────────────────────

    def _parse(self, data: dict, script: ScriptOutput) -> ScenePlan:
        raw_scenes = data.get("scenes", [])
        scenes = []

        for i, s in enumerate(raw_scenes):
            scenes.append(Scene(
                scene_number=s.get("scene_number", i + 1),
                script_segment=s.get("script_segment", ""),
                duration_seconds=float(s.get("duration_seconds", 4.0)),
                visual_prompt=s.get("visual_prompt", script.topic),
                visual_type=self._parse_visual_type(s.get("visual_type", "image")),
                emphasis=self._parse_emphasis(s.get("emphasis", "static"), i),
                transition_in=self._parse_transition(s.get("transition_in", "cut"), i, len(raw_scenes)),
                subtitle_style=s.get("subtitle_style", "normal"),
                emotional_tone=s.get("emotional_tone", "exciting"),
                search_keywords=s.get("search_keywords", [script.topic]),
            ))

        # Normalize durations so they sum to script duration
        scenes = self._normalize_durations(scenes, script.estimated_duration)

        return ScenePlan(
            topic=script.topic,
            total_duration=script.estimated_duration,
            scene_count=len(scenes),
            scenes=scenes,
            background_music_mood=data.get("background_music_mood", "upbeat"),
            color_palette_hint=data.get("color_palette_hint", "vibrant"),
        )

    def _normalize_durations(self, scenes: list[Scene], target: float) -> list[Scene]:
        total = sum(s.duration_seconds for s in scenes)
        if total <= 0:
            per = target / len(scenes)
            for s in scenes:
                s.duration_seconds = per
            return scenes
        scale = target / total
        for s in scenes:
            s.duration_seconds = round(s.duration_seconds * scale, 2)
        # Fix floating point drift: add/subtract from last scene
        diff = target - sum(s.duration_seconds for s in scenes)
        scenes[-1].duration_seconds = round(scenes[-1].duration_seconds + diff, 2)
        return scenes

    def _parse_emphasis(self, raw: str, index: int) -> Emphasis:
        mapping = {
            "zoom_in": Emphasis.ZOOM_IN,
            "zoom_out": Emphasis.ZOOM_OUT,
            "pan_left": Emphasis.PAN_LEFT,
            "pan_right": Emphasis.PAN_RIGHT,
            "ken_burns": Emphasis.KEN_BURNS,
            "static": Emphasis.STATIC,
        }
        return mapping.get(raw.lower(), Emphasis.KEN_BURNS if index == 0 else Emphasis.STATIC)

    def _parse_visual_type(self, raw: str) -> VisualType:
        return VisualType.VIDEO_CLIP if "video" in raw.lower() else VisualType.IMAGE

    def _parse_transition(self, raw: str, index: int, total: int) -> Transition:
        mapping = {
            "cut": Transition.CUT,
            "fade": Transition.FADE,
            "cross_dissolve": Transition.CROSS_DISSOLVE,
        }
        # Force first scene to fade in, last to fade out
        if index == 0:
            return Transition.FADE
        if index == total - 1:
            return Transition.FADE
        return mapping.get(raw.lower(), Transition.CUT)
