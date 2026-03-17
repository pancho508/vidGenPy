# Book → Video Pipeline

A fully local, script-based pipeline that converts EPUB/PDF/TXT books into short narrated summary videos (~10 minutes) with AI-generated visuals.

## Features

- **100% Local Processing** - No cloud APIs required
- **Unix-style Pipeline** - Each stage does one thing well
- **Restartable** - Resume from any failed step
- **File-based State** - No database needed for MVP

## Tech Stack

- **LLM**: Mistral via Ollama (local)
- **Image Generation**: SDXL via ComfyUI (local)
- **Narration**: macOS `say` command
- **Transcription**: Whisper.cpp (local)
- **Video Assembly**: FFmpeg

## Prerequisites

See [SETUP_COMPLETE.md](SETUP_COMPLETE.md) for complete installation instructions.

**Required:**
- macOS (Apple Silicon recommended)
- 16GB RAM minimum
- Ollama with Mistral model
- ComfyUI with SDXL model
- FFmpeg, Whisper.cpp, Pandoc, Poppler
- Python 3.11+

## Installation

1. **Activate virtual environment:**
   ```bash
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment:**
   ```bash
   cp .env.example .env
   # Edit .env with your local paths if needed
   ```

4. **Verify setup:**
   ```bash
   python check_environment.py
   ```

## Quick Start

1. **Add a book:**
   ```bash
   # Place your book in data/books/
   cp ~/metamorphosis_kafka,\ franz.epub data/books/
   ```

2. **Run the pipeline:**
   ```bash
   # Full pipeline
   python pipeline/run_pipeline.py --book metamorphosis_kafka_franz
   
   # Or run stages individually
   python pipeline/01_extract_text.py --book metamorphosis_kafka_franz
   python pipeline/02_chunk_text.py --book metamorphosis_kafka_franz
   # ... and so on
   ```

3. **Get your video:**
   ```bash
   # Output will be in data/videos/metamorphosis_kafka_franz.mp4
   ```

## Pipeline Stages

1. **Extract Text** - Convert EPUB/PDF/TXT to plain text
2. **Chunk Text** - Split into token-bounded chunks
3. **Summarize Chunks** - Summarize each chunk with Mistral
4. **Reduce Summaries** - Merge into book-level summary
5. **Generate Script** - Create 10-minute narration script
6. **Extract Scenes** - Plan visual scenes
7. **Generate Images** - Create images with SDXL
8. **Generate Audio** - Narrate with macOS TTS
9. **Generate Subtitles** - Transcribe with Whisper
10. **Assemble Video** - Combine everything with FFmpeg

## Directory Structure

```
vidGenPy/
├── config/              # Configuration and prompts
├── data/                # All pipeline data
│   ├── books/          # Input books (.epub, .pdf, .txt)
│   ├── text/           # Extracted text
│   ├── chunks/         # Text chunks
│   ├── scripts/        # Generated scripts
│   ├── images/         # Generated images
│   ├── audio/          # Narration audio
│   ├── videos/         # Final videos
│   └── logs/           # Processing logs
├── pipeline/           # Pipeline stage scripts
├── src/                # Shared utilities
└── tests/              # Tests
```

## Configuration

### Environment Variables (.env)

```env
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=mistral
COMFYUI_URL=http://localhost:8188
FFMPEG_PATH=/opt/homebrew/bin/ffmpeg
WHISPER_PATH=/opt/homebrew/bin/whisper-cli
SAY_VOICE=Daniel
```

### Pipeline Settings (config/settings.yaml)

```yaml
target_video_minutes: 10
target_script_words: 1400
chunk_token_size: 1800
scene_count: 10
image_width: 1024
image_height: 1024
```

## CLI Usage

Each stage supports:

```bash
# Process specific book
python pipeline/01_extract_text.py --book my_book

# Process all books
python pipeline/01_extract_text.py --all

# Force re-processing
python pipeline/01_extract_text.py --book my_book --force

# Verbose logging
python pipeline/01_extract_text.py --book my_book --verbose
```

## Development

Run tests:
```bash
pytest
```

## Troubleshooting

**Ollama not running:**
```bash
brew services start ollama
```

**ComfyUI not accessible:**
```bash
cd ComfyUI
python main.py
```

**Check system health:**
```bash
python check_environment.py
```

## Documentation

- [PIPELINE_SPEC.md](PIPELINE_SPEC.md) - Complete pipeline specification
- [SETUP_COMPLETE.md](SETUP_COMPLETE.md) - Installation and setup guide

## License

MIT
