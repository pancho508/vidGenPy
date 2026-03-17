# BOOK → VIDEO LOCAL PIPELINE SPEC

## Purpose

Build a fully local, script-based pipeline that converts EPUB/PDF/TXT books into short narrated summary videos (~10 minutes) with AI-generated visuals, Mac text-to-speech narration, subtitles, and final video assembly.

This document is written as an implementation spec for GitHub Copilot to use as a reference while building the project.

---

## 1. Project Goal

We want a local-first pipeline that:

1. Reads books from a source folder.
2. Extracts plain text from EPUB/PDF/TXT files.
3. Chunks the text into token-bounded pieces.
4. Summarizes each chunk using a local Ollama model.
5. Reduces those chunk summaries into a coherent book-level summary.
6. Generates a final 10-minute narration script.
7. Extracts scene prompts from the script.
8. Generates images locally using SDXL.
9. Generates narration audio using the macOS `say` command.
10. Generates subtitles using `whisper.cpp`.
11. Assembles everything into a final MP4 using `ffmpeg`.

The system must be designed as a collection of small Python scripts that pass files from one folder to the next.

This is intentionally **not** a web app and **not** a monolithic TypeScript service.

---

## 2. Design Principles

### 2.1 Unix-style pipeline

Each stage should do one thing well.

Each stage should:

* read from a known input folder
* write to a known output folder
* skip work if output already exists
* log clearly
* fail independently without corrupting other stages

### 2.2 Local-only execution

All AI/media generation must run locally on the machine.

### 2.3 Restartable pipeline

If the process fails halfway through, rerunning should continue from the last completed step.

### 2.4 File-based state

Do not depend on a database for MVP.
Use file existence and small metadata JSON files as state tracking.

### 2.5 Deterministic naming

All files for a given book must share the same book ID so every stage can find the correct assets.

---

## 3. Target Machine / Constraints

Target hardware:

* Apple Silicon Mac (M3)
* 16 GB RAM

Chosen local tools:

* LLM: `mistral` via Ollama
* Image generation: SDXL via ComfyUI
* Narration: macOS `say`
* Subtitle generation: `whisper.cpp`
* Video assembly: `ffmpeg`

Why this stack:

* fast enough for local batch processing
* simpler than the previous TypeScript full-app approach
* scriptable
* debuggable
* minimal external dependencies

---

## 4. High-Level Pipeline

```text
books/
  ↓
01_extract_text.py
  ↓
text/
  ↓
02_chunk_text.py
  ↓
chunks/
  ↓
03_summarize_chunks.py
  ↓
chunk_summaries/
  ↓
04_reduce_summaries.py
  ↓
book_summaries/
  ↓
05_generate_script.py
  ↓
scripts/
  ↓
06_extract_scenes.py
  ↓
scene_plans/
  ↓
07_generate_images.py
  ↓
images/
  ↓
08_generate_audio.py
  ↓
audio/
  ↓
09_generate_subtitles.py
  ↓
subtitles/
  ↓
10_assemble_video.py
  ↓
videos/
```

Optional wrapper:

* `run_pipeline.py` → runs all stages in order for one book or all books

---

## 5. Directory Structure

```text
book_video_pipeline/
├── README.md
├── requirements.txt
├── .env.example
├── config/
│   ├── settings.yaml
│   └── prompts/
│       ├── chunk_summary.txt
│       ├── reduce_summary.txt
│       ├── video_script.txt
│       ├── scene_extraction.txt
│       └── image_prompt_refine.txt
├── data/
│   ├── books/
│   ├── text/
│   ├── chunks/
│   ├── chunk_summaries/
│   ├── book_summaries/
│   ├── scripts/
│   ├── scene_plans/
│   ├── images/
│   ├── audio/
│   ├── subtitles/
│   ├── videos/
│   ├── thumbnails/
│   ├── logs/
│   └── manifests/
├── pipeline/
│   ├── 01_extract_text.py
│   ├── 02_chunk_text.py
│   ├── 03_summarize_chunks.py
│   ├── 04_reduce_summaries.py
│   ├── 05_generate_script.py
│   ├── 06_extract_scenes.py
│   ├── 07_generate_images.py
│   ├── 08_generate_audio.py
│   ├── 09_generate_subtitles.py
│   ├── 10_assemble_video.py
│   └── run_pipeline.py
├── src/
│   ├── utils/
│   ├── clients/
│   ├── models/
│   └── services/
└── tests/
```

---

## 6. Naming Convention

Every book needs a stable `book_id`.

Rule:

* derive from filename
* lowercase
* replace spaces with underscores
* remove special characters except `_` and `-`

Example:

* `Maps of Meaning.epub` → `maps_of_meaning`

Generated files:

```text
books/maps_of_meaning.epub
text/maps_of_meaning.txt
chunks/maps_of_meaning/chunk_0001.txt
chunks/maps_of_meaning/chunk_0002.txt
chunk_summaries/maps_of_meaning/chunk_0001.summary.txt
book_summaries/maps_of_meaning.summary.txt
scripts/maps_of_meaning.script.txt
scene_plans/maps_of_meaning.scenes.json
images/maps_of_meaning/scene_01.png
images/maps_of_meaning/scene_02.png
audio/maps_of_meaning.aiff
audio/maps_of_meaning.wav
subtitles/maps_of_meaning.srt
videos/maps_of_meaning.mp4
manifests/maps_of_meaning.json
```

---

## 7. Manifest File

For each book create a manifest JSON file that tracks status.

Example:

```json
{
  "book_id": "maps_of_meaning",
  "source_file": "data/books/maps_of_meaning.epub",
  "format": "epub",
  "status": {
    "text_extracted": true,
    "text_chunked": true,
    "chunks_summarized": false,
    "summary_reduced": false,
    "script_generated": false,
    "scenes_extracted": false,
    "images_generated": false,
    "audio_generated": false,
    "subtitles_generated": false,
    "video_assembled": false
  },
  "metrics": {
    "word_count": 0,
    "chunk_count": 0,
    "scene_count": 0,
    "target_video_seconds": 600
  },
  "timestamps": {}
}
```

The manifest is optional for stage execution but strongly recommended for observability.

---

## 8. Configuration

Use `.env` for machine/service paths and `settings.yaml` for pipeline tuning.

### 8.1 `.env.example`

```env
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=mistral
COMFYUI_URL=http://localhost:8188
FFMPEG_PATH=/opt/homebrew/bin/ffmpeg
WHISPER_PATH=/opt/homebrew/bin/whisper-cli
SAY_VOICE=Daniel
```

### 8.2 `settings.yaml`

```yaml
target_video_minutes: 10
target_script_words: 1400
chunk_token_size: 1800
chunk_overlap_tokens: 150
max_parallel_summaries: 2
scene_count: 10
image_width: 1024
image_height: 1024
image_steps: 25
subtitle_language: en
```

---

## 9. Shared Utility Modules

Create reusable modules in `src/`.

### 9.1 `src/utils/files.py`

Responsibilities:

* ensure directories exist
* list source books
* derive book ID
* write/read text files
* write/read JSON

### 9.2 `src/utils/logging.py`

Responsibilities:

* standard logger
* per-book log context
* file + console logging

### 9.3 `src/utils/process.py`

Responsibilities:

* safely run subprocess commands
* capture stdout/stderr
* timeout support
* helpful errors

### 9.4 `src/utils/text.py`

Responsibilities:

* normalize whitespace
* estimate word count
* sentence splitting
* safe truncation

### 9.5 `src/utils/tokens.py`

Responsibilities:

* token counting
* chunking by token size
* overlap logic

Use `tiktoken` or a lightweight token approximation if needed.

---

## 10. Stage 1 — Extract Text

Script: `pipeline/01_extract_text.py`

### Goal

Convert EPUB, PDF, or TXT books into normalized plain text files.

### Inputs

* `data/books/*.epub`
* `data/books/*.pdf`
* `data/books/*.txt`

### Outputs

* `data/text/{book_id}.txt`

### Implementation details

#### EPUB

Preferred tools:

* `ebooklib` or `pandoc` fallback

Approach:

* extract document items
* strip HTML tags
* merge chapters into one clean plain-text output

#### PDF

Preferred tools:

* `pdftotext` command or `pypdf`

Approach:

* extract page text
* join pages
* remove repeated line breaks

#### TXT

Approach:

* copy/normalize

### Normalization

* unify line endings
* collapse extra spaces
* preserve paragraph boundaries where possible
* remove table of contents noise if easy, but this is optional for MVP

### Skip rule

If `data/text/{book_id}.txt` already exists, skip unless `--force` is passed.

### CLI

```bash
python pipeline/01_extract_text.py --book maps_of_meaning
python pipeline/01_extract_text.py --all
```

---

## 11. Stage 2 — Chunk Text

Script: `pipeline/02_chunk_text.py`

### Goal

Split a book text into token-bounded chunks for local LLM summarization.

### Inputs

* `data/text/{book_id}.txt`

### Outputs

* `data/chunks/{book_id}/chunk_0001.txt`
* `data/chunks/{book_id}/chunk_0002.txt`
* etc.

### Why token chunking instead of chapter splitting

Chapters vary too much in size.
LLM latency becomes unpredictable.
Token-bounded chunks make runtime predictable.

### Rules

* target ~1800 tokens per chunk
* overlap ~150 tokens
* do best-effort sentence boundary alignment
* avoid splitting in the middle of a sentence if possible

### Metadata

Write `data/chunks/{book_id}/index.json`:

```json
{
  "book_id": "maps_of_meaning",
  "chunk_count": 123,
  "chunk_token_size": 1800,
  "overlap_tokens": 150
}
```

### Skip rule

Skip if chunk directory exists and contains chunks, unless `--force`.

---

## 12. Stage 3 — Summarize Chunks

Script: `pipeline/03_summarize_chunks.py`

### Goal

Summarize each chunk into concise notes using local Ollama `mistral`.

### Inputs

* `data/chunks/{book_id}/chunk_*.txt`

### Outputs

* `data/chunk_summaries/{book_id}/chunk_0001.summary.txt`
* etc.

### Model

Use Ollama model:

* `mistral`

### Why this model

* strong enough for summarization
* faster than `llama3:8b`
* better suited to local batch processing on M3 + 16 GB RAM

### Prompt goal

For each chunk, create a concise summary focused on:

* key ideas
* important events if narrative
* useful concepts for a short educational video

### Recommended prompt

```text
You are summarizing a section of a book for a future 10-minute video.

Return:
1. 3-5 bullet points of the most important ideas
2. Important names, concepts, or events
3. A one-paragraph plain-English explanation

Be concise and factual.
Do not add ideas not present in the text.
```

### Performance requirements

* process one chunk at a time or with max parallelism 2
* each request must be bounded in size
* never submit full chapters if they exceed chunk size

### Reliability

* one output file per chunk
* if a summary file already exists, skip that chunk
* log failures per chunk without losing already completed outputs

### Optional extension

Use a content hash to skip previously summarized identical chunks.

---

## 13. Stage 4 — Reduce Summaries

Script: `pipeline/04_reduce_summaries.py`

### Goal

Merge all chunk summaries into one coherent book-level summary.

### Inputs

* `data/chunk_summaries/{book_id}/*.summary.txt`

### Outputs

* `data/book_summaries/{book_id}.summary.txt`

### Strategy

Use map-reduce summarization.

#### Map step

Already done in stage 3.

#### Reduce step

Combine chunk summaries into batches if needed, then reduce again.

Example:

* 120 chunk summaries
* reduce every 20 into 6 intermediate summaries
* reduce those 6 into 1 final summary

### Prompt

```text
You are combining partial book summaries into one coherent overview.

Create:
1. A short overview of the book
2. The most important themes
3. The best ideas to include in a 10-minute summary video
4. Any recurring symbols, characters, or arguments

Keep the output organized and concise.
```

### Why this stage matters

This is what turns fragmented chunk outputs into a book-level understanding.

---

## 14. Stage 5 — Generate Final Video Script

Script: `pipeline/05_generate_script.py`

### Goal

Create a narration-ready video script of about 10 minutes.

### Inputs

* `data/book_summaries/{book_id}.summary.txt`

### Outputs

* `data/scripts/{book_id}.script.txt`

### Target

* ~1300 to 1500 words
* clear spoken English
* easy to narrate
* structured for a visual summary video

### Desired script structure

```text
Title
Hook / opening question
Short intro to the book
5-7 main ideas or story beats
Conclusion / takeaway
```

### Prompt

```text
Write a spoken YouTube-style script for a 10-minute summary video.

Requirements:
- target about 1400 words
- clear spoken language
- coherent flow from intro to conclusion
- educational but engaging
- do not sound overly dramatic or clickbait-y
- base the script only on the provided summary

Include natural transitions between sections.
```

### Important constraint

The script should be optimized for narration by macOS `say`, so avoid:

* awkward punctuation overload
* strange formatting
* very long bullet lists
* excessive quotes

---

## 15. Stage 6 — Extract Scene Plan

Script: `pipeline/06_extract_scenes.py`

### Goal

Convert the script into a scene plan for images.

### Inputs

* `data/scripts/{book_id}.script.txt`

### Outputs

* `data/scene_plans/{book_id}.scenes.json`

### Output shape

Create around 8 to 12 scenes.
Each scene should include:

* scene number
* script excerpt
* start and end sentence indices if useful
* image prompt
* visual style notes
* optional motion cue for video pan/zoom

Example JSON:

```json
[
  {
    "scene_number": 1,
    "title": "Opening",
    "script_excerpt": "What if the chaos in your life was not random...",
    "image_prompt": "A solitary figure standing in a symbolic landscape between order and chaos, cinematic illustration, dramatic lighting, detailed digital painting",
    "duration_seconds": 12
  }
]
```

### Prompt

```text
Break this narration script into 10 visual scenes for an explainer video.

For each scene provide:
- short scene title
- 1-2 sentence excerpt from the script that the image supports
- one detailed visual prompt suitable for SDXL
- estimated duration in seconds

The images should be symbolic, cinematic, and coherent.
Avoid text in the image.
```

### Why not 20+ scenes

For MVP, 8-12 strong images with motion effects are enough.
This reduces generation time.

---

## 16. Stage 7 — Generate Images

Script: `pipeline/07_generate_images.py`

### Goal

Generate local images with SDXL through ComfyUI.

### Inputs

* `data/scene_plans/{book_id}.scenes.json`

### Outputs

* `data/images/{book_id}/scene_01.png`
* etc.

### Model choice

Use SDXL as the default model.

### Why SDXL

* strong quality-to-speed balance
* works well locally on Apple Silicon via ComfyUI
* suitable for symbolic/illustrative scenes

### Requirements

* generate 1 image per scene
* 1024x1024 recommended for reuse and crop flexibility
* no text rendered inside images
* style should be visually consistent across scenes

### ComfyUI integration

Possible approaches:

1. direct API call to a saved workflow template
2. JSON workflow per scene with prompt injection

### Recommended implementation

Use a base ComfyUI workflow JSON template and replace:

* prompt text
* seed
* output filename

### Skip rule

Skip image generation if output file already exists.

### Optional enhancement

Add a shared style prefix to all prompts, for example:

* cinematic illustration
* symbolic visual storytelling
* dramatic light and shadow
* detailed concept art

---

## 17. Stage 8 — Generate Audio

Script: `pipeline/08_generate_audio.py`

### Goal

Generate narration from the script using macOS `say`.

### Inputs

* `data/scripts/{book_id}.script.txt`

### Outputs

* `data/audio/{book_id}.aiff`
* `data/audio/{book_id}.wav`

### Why `say`

* built into macOS
* fast
* zero extra model complexity
* reliable for MVP

### Command example

```bash
say -v Daniel -o data/audio/maps_of_meaning.aiff --file-format=AIFF input.txt
```

### Then convert to WAV

Use ffmpeg:

```bash
ffmpeg -y -i input.aiff output.wav
```

### Requirements

* pick a default voice from `.env`
* keep script text cleaned before passing to `say`
* remove markdown headers if needed

### Optional future enhancement

Support alternate voices or split audio by script sections.

---

## 18. Stage 9 — Generate Subtitles

Script: `pipeline/09_generate_subtitles.py`

### Goal

Generate subtitles from the narration audio using `whisper.cpp`.

### Inputs

* `data/audio/{book_id}.wav`

### Outputs

* `data/subtitles/{book_id}.srt`

### Why use speech-to-text instead of generating timestamps from script directly

This keeps subtitle timing aligned with actual synthesized speech.

### Command pattern

```bash
whisper-cli -m model.bin -f input.wav -osrt
```

### Requirements

* store subtitle file in standard SRT format
* fail clearly if Whisper model file is missing

---

## 19. Stage 10 — Assemble Final Video

Script: `pipeline/10_assemble_video.py`

### Goal

Combine images, narration, and subtitles into the final MP4.

### Inputs

* scene plan JSON
* generated scene images
* narration WAV
* subtitle SRT

### Outputs

* `data/videos/{book_id}.mp4`

### Assembly strategy

Use a slideshow approach with slow zoom/pan effects.

### Requirements

* total duration should match audio length
* distribute scene durations based on scene plan
* use Ken Burns style motion to avoid static visuals
* burn subtitles or optionally include as soft subs
* output H.264 MP4

### FFmpeg tasks

* image sequence to video timeline
* audio muxing
* subtitle overlay
* scaling/padding to final target size

### Suggested output defaults

* resolution: 1280x720 for MVP
* codec: libx264
* pixel format: yuv420p
* audio codec: AAC

### Optional enhancement

Generate a thumbnail from the strongest scene.

---

## 20. Orchestrator Script

Script: `pipeline/run_pipeline.py`

### Goal

Run all stages in sequence for one book or all books.

### Example usage

```bash
python pipeline/run_pipeline.py --book maps_of_meaning
python pipeline/run_pipeline.py --all
```

### Requirements

* call each stage in order
* respect skip behavior
* allow `--from-step` and `--to-step`
* print a clear summary at the end

Example:

```bash
python pipeline/run_pipeline.py --book maps_of_meaning --from-step 3
```

---

## 21. CLI Requirements

Each script should support consistent CLI flags:

* `--book <book_id>`
* `--all`
* `--force`
* `--dry-run` where sensible
* `--verbose`

Do not require the orchestrator for every action.
Each step must be independently runnable.

---

## 22. Logging Requirements

All scripts must log:

* start/end of each stage
* input/output paths
* skip events
* per-chunk errors
* elapsed time

Log destinations:

* console
* `data/logs/pipeline.log`
* optional `data/logs/{book_id}.log`

---

## 23. Error Handling

### Required behavior

* one failed chunk summary should not erase completed summaries
* missing source files should produce a clear error
* failed external commands must log stdout/stderr
* the pipeline must be restartable after a failure

### Examples

* if ComfyUI is down, stage 7 should fail cleanly
* if Ollama is down, stage 3 or 4 should fail cleanly
* if Whisper is missing, stage 9 should fail with setup instructions

---

## 24. Testing Strategy

### MVP tests

Create lightweight tests for:

* book ID normalization
* file path generation
* text chunking boundaries
* manifest updates
* prompt template filling
* scene plan schema validation

### Integration smoke tests

Add a small sample TXT book and run:

* extract → chunk → summarize → script

Do not make image/audio/video generation mandatory for the smallest automated tests.

---

## 25. Recommended Python Dependencies

`requirements.txt` should likely include:

```text
pyyaml
requests
python-dotenv
tiktoken
beautifulsoup4
ebooklib
pypdf
pytest
```

Optional:

```text
rich
pydantic
```

---

## 26. Build Order for Copilot

Copilot should implement the project in this order:

### Phase 1 — Skeleton and shared utilities

1. directory scaffolding
2. `.env.example`
3. `settings.yaml`
4. file utilities
5. logging utilities
6. subprocess helper

### Phase 2 — Text pipeline only

7. `01_extract_text.py`
8. `02_chunk_text.py`
9. `03_summarize_chunks.py`
10. `04_reduce_summaries.py`
11. `05_generate_script.py`

At this point we should be able to turn a book into a script.

### Phase 3 — Visual/audio pipeline

12. `06_extract_scenes.py`
13. `07_generate_images.py`
14. `08_generate_audio.py`
15. `09_generate_subtitles.py`
16. `10_assemble_video.py`

### Phase 4 — Orchestration and polish

17. `run_pipeline.py`
18. manifest tracking
19. better logs
20. smoke tests

---

## 27. Non-Goals for MVP

Do **not** build these first:

* web dashboard
* queue worker system
* database
* cloud APIs
* user accounts
* distributed processing
* advanced voice cloning
* multi-language generation

Keep the MVP scriptable and local.

---

## 28. Example End-to-End Flow

Given:

* `data/books/maps_of_meaning.epub`

Expected result:

1. plain text extracted
2. text chunked into token-bounded files
3. each chunk summarized with local `mistral`
4. summaries reduced into one coherent overview
5. 10-minute script written
6. 10 scene prompts extracted
7. 10 SDXL images generated
8. narration WAV generated via `say`
9. subtitles generated via `whisper.cpp`
10. final MP4 assembled in `data/videos/`

---

## 29. Copilot Implementation Notes

When writing code, prefer:

* simple classes only where useful
* mostly functional modules
* explicit file paths
* low magic
* readable subprocess wrappers
* JSON outputs for machine-readable stage metadata

Avoid:

* over-engineering
* premature abstractions
* giant service containers
* hidden side effects

---

## 30. Final Product Definition

The finished tool should let the developer run something like:

```bash
python pipeline/run_pipeline.py --book maps_of_meaning
```

and get:

```text
data/videos/maps_of_meaning.mp4
```

with all intermediate files preserved for debugging and reuse.

---

## 31. First Milestone

The very first milestone is **not** final video generation.
It is:

> Take one EPUB/PDF/TXT file and reliably produce a good 10-minute script locally using `mistral`.

Once that works well, add images, narration, subtitles, and final assembly.

That order matters.
