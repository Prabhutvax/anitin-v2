"""
agents/script_agent.py — Stage 2

Converts a ResearchBundle into a 45-60 second short-form video script.
"""
from utils.models import ResearchBundle, ScriptOutput, SourceType
from utils.llm import call_llm
from agents.research_agent import ResearchAgent


SYSTEM_PROMPT = """You are an expert short-form video scriptwriter specializing in YouTube Shorts, Instagram Reels, and TikTok.

CRITICAL FACT RULES:
- ONLY use information explicitly present in the provided research material.
- NEVER invent facts, statistics, quotes, injuries, suspensions, scandals, controversies, transfers, announcements, or events.
- If research is limited, say less rather than making things up.
- Every claim must be supported by the research material.

Your scripts must:
- Open with a HOOK in the first 5 words that stops the scroll
- Be 120-150 words total
- Sound conversational
- Use short punchy sentences
- Include ONE specific fact ONLY if present in research
- End with a clear payoff or takeaway

Return ONLY the script text."""


MODE_HOOKS = {
    SourceType.NEWS: (
        "Open with urgency — what just happened and why it matters RIGHT NOW."
    ),
    SourceType.YOUTUBE_SENTIMENT: (
        "Open with what people can't stop talking about — the viral angle."
    ),
    SourceType.QUORA: (
        "Open with the most debated or surprising opinion about this topic."
    ),
}


class ScriptAgent:

    def run(self, topic: str, research: ResearchBundle) -> ScriptOutput:
        print(f"\n[ScriptAgent] Generating script for: {topic}")

        research_text = ResearchAgent().summarize_for_script(research)
        mode_instruction = MODE_HOOKS.get(research.source_type, "")

        user_prompt = f"""Topic: {topic}
Source mode: {research.source_type.value}
{mode_instruction}

Research material:
{research_text}

Write the script now. Remember: 120-150 words, strong hook, conversational."""

        script_text = call_llm(SYSTEM_PROMPT, user_prompt, max_tokens=400)
        script_text = script_text.strip()

        word_count = len(script_text.split())
        # 2.5 words/second is natural speaking pace
        estimated_duration = word_count / 2.5

        print(f"[ScriptAgent] ✓ Script generated: {word_count} words, ~{estimated_duration:.0f}s")
        print(f"\n--- SCRIPT PREVIEW ---\n{script_text[:200]}...\n")

        return ScriptOutput(
            topic=topic,
            script=script_text,
            word_count=word_count,
            estimated_duration=estimated_duration,
            source_type=research.source_type,
        )
