# ANITIN V2 — AI Short-Form Video Generator

Generates a complete YouTube Shorts / Reels-ready vertical video (1080×1920)
from any topic — fully automated, no manual editing.

## Pipeline

```
Topic → Research → Script → Scene Plan → Visuals → Voice → Subtitles → MP4
```

---

## Setup (5 minutes)

### 1. Clone and create environment

```bash
cd anitin
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Install FFmpeg

```bash
# Ubuntu / Debian
sudo apt install ffmpeg

# macOS
brew install ffmpeg

# Windows: download from https://ffmpeg.org/download.html and add to PATH
```

### 3. Configure .env

```bash
cp .env.example .env
```

Edit `.env` and add your keys:

| Key | Required | Where to get it |
|---|---|---|
| `ANTHROPIC_API_KEY` | **Yes** (or use Ollama) | https://console.anthropic.com |
| `PEXELS_API_KEY` | Recommended | https://www.pexels.com/api/ — free |
| `PIXABAY_API_KEY` | Recommended | https://pixabay.com/api/docs/ — free |

> **No budget?** Set `USE_OLLAMA=1` in `.env` and run `ollama pull llama3.2:3b`.
> Free visual APIs (Pexels/Pixabay) are free to sign up — no credit card needed.

---

## Usage

### Interactive mode

```bash
python main.py
```

You'll be prompted for topic, source, and voice.

### CLI flags

```bash
# News source
python main.py --topic "Virat Kohli" --source news

# YouTube sentiment
python main.py --topic "Elon Musk" --source youtube

# Specific voice + no cache
python main.py --topic "IPL 2025" --source news --voice en-IN-male --no-cache

# Custom output path
python main.py --topic "AI" --source news --output my_video.mp4
```

### Voice options

| ID | Voice | Accent |
|---|---|---|
| `en-US-male` | Christopher (default) | American |
| `en-US-female` | Jenny | American |
| `en-IN-male` | Prabhat | Indian |
| `en-IN-female` | Neerja | Indian |
| `en-GB-male` | Ryan | British |
| `en-GB-female` | Sonia | British |

---

## Testing stages individually

```bash
python test_stages.py 1    # Research only
python test_stages.py 2    # Research + Script
python test_stages.py 3    # + Scene Plan
python test_stages.py 4    # + Visual Retrieval
python test_stages.py 5    # + Voice
python test_stages.py 6    # + Subtitles
python test_stages.py 7    # Full assembly (produces test_output.mp4)
python test_stages.py all  # Same as 7
```

Start with stage 1. Fix any issues before moving to the next stage.

---

## Folder structure

```
anitin/
├── main.py               ← Run this
├── test_stages.py        ← Test individual stages
├── config.py             ← All settings
├── .env                  ← Your API keys (create from .env.example)
├── requirements.txt
│
├── adapters/
│   ├── base.py
│   ├── news_adapter.py
│   └── youtube_adapter.py
│
├── agents/
│   ├── research_agent.py
│   ├── script_agent.py
│   ├── scene_planner_agent.py   ← Core IP
│   ├── visual_retrieval_agent.py
│   ├── voice_agent.py
│   ├── subtitle_agent.py
│   ├── effects_engine.py
│   └── assembly_agent.py
│
├── utils/
│   ├── models.py         ← All shared data types
│   ├── llm.py            ← LLM caller (Claude + Ollama)
│   └── cache.py          ← File-based caching
│
├── assets/
│   └── music/            ← Drop .mp3 files here for background music
│
├── cache/
│   ├── visuals/          ← Downloaded images/videos (auto-managed)
│   └── research/         ← Cached research bundles (auto-managed)
│
├── outputs/              ← Final MP4 files go here
└── temp/                 ← Intermediate files (voiceover.mp3, etc.)
```

---

## Background music

Drop any royalty-free `.mp3` files into `assets/music/`.
Name them with the mood for auto-selection:
- `upbeat_01.mp3`
- `dramatic_01.mp3`
- `calm_01.mp3`
- `inspiring_01.mp3`

Good sources:
- https://pixabay.com/music/ (free, no attribution required)
- https://freemusicarchive.org
- https://www.youtube.com/audiolibrary

If no music files are present, the video renders without background music.

---

## Troubleshooting

**`edge-tts` fails / no audio**
→ Check internet connection. Try: `edge-tts --voice en-US-ChristopherNeural --text "test" --write-media test.mp3`

**No visuals fetched**
→ Make sure `PEXELS_API_KEY` and `PIXABAY_API_KEY` are set in `.env`.
  The system will use color gradient fallback frames if both are missing.

**LLM returns empty / JSON parse error**
→ Try `python test_stages.py 2` and check the raw output.
  If using Ollama, the model may need more RAM. Try `llama3.2:1b` instead.

**MoviePy errors on subtitle rendering**
→ Install a system font: `sudo apt install fonts-liberation` (Linux)

**Video is slow to render**
→ Normal. Assembly takes 2–5 minutes for a 60s video on a typical laptop.
  Use `--no-cache` only when you want fresh research; visuals are always cached.

---

## Expected output

Running `python main.py --topic "Virat Kohli" --source news`:

```
  Topic  : Virat Kohli
  Source : news
  Voice  : en-US-male
  Cache  : on

  ── Step 1/7: Research ─────────────────────────────
  [NewsAdapter] Fetching news for: Virat Kohli
  [ResearchAgent] ✓ 4 documents ranked and ready

  ── Step 2/7: Script Generation ────────────────────
  [ScriptAgent] ✓ Script generated: 138 words, ~55s

  ── Step 3/7: Scene Planning ───────────────────────
  [ScenePlannerAgent] ✓ 8 scenes planned, total 55.2s

  ── Step 4/7: Visual Retrieval ─────────────────────
  [VisualRetrievalAgent] ✓ All scenes have visuals

  ── Step 5/7: Voice Generation ─────────────────────
  [VoiceAgent] ✓ edge-tts complete, 138 word timings

  ── Step 6/7: Subtitle Generation ──────────────────
  [SubtitleAgent] ✓ 35 subtitle lines ready

  ── Step 7/7: Video Assembly ───────────────────────
  [AssemblyAgent] ✓ Done in 187s — 22.4 MB

  ═══════════════════════════════════════════════════
    ✅  VIDEO GENERATED SUCCESSFULLY
  ═══════════════════════════════════════════════════
    File     : outputs/virat_kohli_20250101_143022.mp4
    Duration : 55.2s
    Size     : 22.4 MB
    Time     : 210s total
  ═══════════════════════════════════════════════════
```
