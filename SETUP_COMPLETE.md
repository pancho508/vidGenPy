# Book → Video Pipeline - Setup Complete! 🎉

This document summarizes the local AI environment setup completed on your macOS Apple Silicon machine.

## ✅ What Was Installed

### 1. System Tools
- **Homebrew** - Package manager
- **Git** - Version control
- **Python 3.11** - Required for ComfyUI compatibility
- **FFmpeg** - Video assembly
- **Pandoc** - Document conversion
- **Poppler** - PDF text extraction
- **Wget** - File downloads

### 2. Python Environment
- Virtual environment created at `venv/` using Python 3.11.15
- All required packages installed:
  - pyyaml, requests, python-dotenv
  - tiktoken, beautifulsoup4, ebooklib
  - pypdf, rich, pytest, tqdm, pydantic

### 3. AI Models & Tools

#### Ollama (Local LLM)
- ✅ Installed via Homebrew
- ✅ Running as background service
- ✅ Mistral 7B Instruct model downloaded (~4.4 GB)
- 📍 API endpoint: http://localhost:11434

#### ComfyUI (Stable Diffusion XL)
- ✅ Cloned from GitHub
- ✅ Dependencies installed
- ✅ Models directory created at `ComfyUI/models/checkpoints/`
- ⚠️ **Action Required**: Download SDXL model (see below)
- 📍 Web UI: http://localhost:8188 (when running)

#### Whisper.cpp (Subtitle Generation)
- ✅ Installed via Homebrew (whisper-cli command)
- ✅ Base English model downloaded (141 MB)
- 📍 Model location: `models/whisper/ggml-base.en.bin`

#### macOS Text-to-Speech
- ✅ Built-in (no installation needed)
- ✅ Daniel voice verified and available

### 4. Project Structure
```
vidGenPy/
├── .env                    # Environment configuration
├── check_environment.py    # Health check script
├── venv/                   # Python virtual environment
├── ComfyUI/               # Stable Diffusion interface
├── models/
│   └── whisper/           # Whisper model files
└── data/
    ├── books/             # Input book files
    ├── text/              # Extracted text
    ├── chunks/            # Text chunks
    ├── chunk_summaries/   # Individual summaries
    ├── book_summaries/    # Complete book summaries
    ├── scripts/           # Video scripts
    ├── scene_plans/       # Scene descriptions
    ├── images/            # Generated images
    ├── audio/             # Narration audio
    ├── subtitles/         # Generated subtitles
    ├── videos/            # Final videos
    ├── logs/              # Processing logs
    └── manifests/         # Pipeline metadata
```

## 📋 Environment Configuration

Your `.env` file is configured with:
```bash
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=mistral
COMFYUI_URL=http://localhost:8188
FFMPEG_PATH=/opt/homebrew/bin/ffmpeg
WHISPER_MODEL=models/whisper/ggml-base.en.bin
SAY_VOICE=Daniel
```

## 🚀 Getting Started

### 1. Download SDXL Model (Required)

ComfyUI needs at least one Stable Diffusion XL model. Download one of these:

**Option A: Standard SDXL** (6.9 GB)
```bash
cd ComfyUI/models/checkpoints
wget https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors
```

**Option B: Community Models** (often better quality)
- [DreamShaperXL](https://civitai.com/models/112902/dreamshaper-xl)
- [JuggernautXL](https://civitai.com/models/133005/juggernaut-xl)

Download the `.safetensors` file and place it in `ComfyUI/models/checkpoints/`

### 2. Activate Virtual Environment

Always activate the virtual environment before running Python scripts:
```bash
source venv/bin/activate
```

### 3. Start ComfyUI (When Needed)

In a separate terminal:
```bash
cd ComfyUI
source ../venv/bin/activate
python main.py
```

Then access the UI at http://localhost:8188

### 4. Verify Your Setup

Run the health check script anytime:
```bash
./check_environment.py
```

## 🔧 Service Management

### Ollama
```bash
# Start Ollama service
brew services start ollama

# Stop Ollama service
brew services stop ollama

# Check if running
curl http://localhost:11434/api/tags
```

### ComfyUI
```bash
# Start (foreground)
cd ComfyUI && python main.py

# Access UI
open http://localhost:8188
```

## 💾 Disk Usage Summary

Total space used by AI models:
- Mistral 7B: ~4.4 GB
- Whisper base.en: ~141 MB
- ComfyUI: ~500 MB
- SDXL model: ~6-7 GB (when downloaded)

**Total: ~11 GB**

## 🧪 Testing the Pipeline Components

### Test Ollama LLM
```bash
ollama run mistral "Summarize the key themes in Alice in Wonderland"
```

### Test Whisper
```bash
# Create a test audio file first
say -v Daniel "Testing whisper transcription" -o test.aiff

# Transcribe it
whisper-cli -m models/whisper/ggml-base.en.bin -f test.aiff
```

### Test Text-to-Speech
```bash
say -v Daniel "This pipeline will transform books into engaging videos"
```

### Test FFmpeg
```bash
ffmpeg -version
```

## 📝 Next Steps for Development

1. **Create pipeline modules:**
   - Book parser (EPUB/PDF → text)
   - Text chunker
   - LLM summarizer (using Ollama)
   - Script generator
   - Image prompt generator
   - ComfyUI API integration
   - TTS narration generator
   - Subtitle generator (using Whisper)
   - Video assembler (using FFmpeg)

2. **Create main pipeline orchestrator**
   - Sequential processing to manage memory
   - Progress tracking
   - Error handling and retry logic

3. **Add sample book for testing**
   - Place in `data/books/`
   - Test end-to-end pipeline

## 🔍 Troubleshooting

### If Ollama won't start:
```bash
brew services restart ollama
```

### If Python packages are missing:
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### If ComfyUI fails to start:
```bash
cd ComfyUI
source ../venv/bin/activate
pip install -r requirements.txt --upgrade
```

### Check system resources:
```bash
# Monitor memory usage
top

# Check disk space
df -h

# Stop unnecessary services if memory is low
brew services stop ollama  # when not in use
```

## 🎯 Pipeline Execution Strategy

Because you have 16GB RAM, run pipeline stages sequentially:

1. **Text Processing** (low memory)
   - Parse book → chunks → summaries
   
2. **Script Generation** (medium memory, Ollama running)
   - Generate video script from summaries
   
3. **Image Generation** (high memory, start ComfyUI)
   - Generate images for each scene
   - Stop ComfyUI when done
   
4. **Audio Generation** (low memory)
   - Generate narration with TTS
   - Generate subtitles with Whisper
   
5. **Video Assembly** (medium memory)
   - Combine images, audio, and subtitles with FFmpeg

## 📚 Resources

- [Ollama Documentation](https://github.com/ollama/ollama)
- [ComfyUI Documentation](https://github.com/comfyanonymous/ComfyUI)
- [Whisper.cpp Repository](https://github.com/ggerganov/whisper.cpp)
- [FFmpeg Documentation](https://ffmpeg.org/documentation.html)

---

**Setup completed:** March 16, 2026
**Machine:** Apple Silicon Mac (M3)
**All systems operational** ✅
