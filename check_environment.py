#!/usr/bin/env python3
"""
Environment Health Check Script
Verifies that all dependencies and models for the Book → Video pipeline are installed correctly.
"""

import os
import sys
import subprocess
import requests
from pathlib import Path
from rich.console import Console
from rich.table import Table

console = Console()

def check_ollama():
    """Check if Ollama is running and Mistral model is installed."""
    console.print("\n[bold cyan]Checking Ollama...[/bold cyan]")
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            data = response.json()
            models = [model.get('name', '') for model in data.get('models', [])]
            
            if any('mistral' in model.lower() for model in models):
                console.print("  ✓ Ollama is running", style="green")
                console.print("  ✓ Mistral model is installed", style="green")
                return True
            else:
                console.print("  ✓ Ollama is running", style="green")
                console.print("  ✗ Mistral model not found", style="red")
                return False
        else:
            console.print("  ✗ Ollama is not responding correctly", style="red")
            return False
    except requests.exceptions.RequestException as e:
        console.print(f"  ✗ Ollama is not running: {e}", style="red")
        console.print("  → Run: brew services start ollama", style="yellow")
        return False


def check_comfyui():
    """Check if ComfyUI is installed (not necessarily running)."""
    console.print("\n[bold cyan]Checking ComfyUI...[/bold cyan]")
    comfyui_path = Path("ComfyUI")
    
    if comfyui_path.exists() and comfyui_path.is_dir():
        console.print("  ✓ ComfyUI is installed", style="green")
        
        # Check for checkpoints directory
        checkpoints_path = comfyui_path / "models" / "checkpoints"
        if checkpoints_path.exists():
            console.print("  ✓ Checkpoints directory exists", style="green")
            
            # List available models
            models = list(checkpoints_path.glob("*.safetensors"))
            if models:
                console.print(f"  ✓ Found {len(models)} SDXL model(s)", style="green")
            else:
                console.print("  ⚠ No SDXL models found in checkpoints/", style="yellow")
                console.print("  → Download SDXL model to ComfyUI/models/checkpoints/", style="yellow")
        else:
            console.print("  ✗ Checkpoints directory not found", style="red")
            return False
        
        # Try to check if ComfyUI is running
        try:
            response = requests.get("http://localhost:8188", timeout=2)
            console.print("  ✓ ComfyUI is running", style="green")
        except requests.exceptions.RequestException:
            console.print("  ⚠ ComfyUI is not currently running", style="yellow")
            console.print("  → To start: cd ComfyUI && python main.py", style="yellow")
        
        return True
    else:
        console.print("  ✗ ComfyUI not found", style="red")
        return False


def check_ffmpeg():
    """Check if ffmpeg is installed."""
    console.print("\n[bold cyan]Checking FFmpeg...[/bold cyan]")
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0]
            console.print(f"  ✓ {version_line}", style="green")
            return True
        else:
            console.print("  ✗ FFmpeg not working correctly", style="red")
            return False
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        console.print(f"  ✗ FFmpeg not found: {e}", style="red")
        console.print("  → Run: brew install ffmpeg", style="yellow")
        return False


def check_whisper():
    """Check if Whisper model exists."""
    console.print("\n[bold cyan]Checking Whisper...[/bold cyan]")
    
    # Check whisper-cpp installation (command is whisper-cli)
    try:
        result = subprocess.run(
            ["which", "whisper-cli"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            console.print("  ✓ whisper-cpp is installed", style="green")
        else:
            console.print("  ✗ whisper-cli not found", style="red")
            console.print("  → Run: brew install whisper-cpp", style="yellow")
            return False
    except subprocess.TimeoutExpired:
        console.print("  ✗ Error checking whisper-cli", style="red")
        return False
    
    # Check model file
    model_path = Path("models/whisper/ggml-base.en.bin")
    if model_path.exists():
        size_mb = model_path.stat().st_size / (1024 * 1024)
        console.print(f"  ✓ Whisper model found ({size_mb:.1f} MB)", style="green")
        return True
    else:
        console.print("  ✗ Whisper model not found", style="red")
        console.print("  → Expected at: models/whisper/ggml-base.en.bin", style="yellow")
        return False


def check_python_deps():
    """Check if required Python packages are installed."""
    console.print("\n[bold cyan]Checking Python Dependencies...[/bold cyan]")
    
    # Map package names to their import names
    required_packages = {
        "pyyaml": "yaml",
        "requests": "requests",
        "python-dotenv": "dotenv",
        "tiktoken": "tiktoken",
        "beautifulsoup4": "bs4",
        "ebooklib": "ebooklib",
        "pypdf": "pypdf",
        "rich": "rich",
        "pytest": "pytest",
        "tqdm": "tqdm",
        "pydantic": "pydantic"
    }
    
    missing = []
    for package_name, import_name in required_packages.items():
        try:
            __import__(import_name)
        except ImportError:
            missing.append(package_name)
    
    if not missing:
        console.print(f"  ✓ All {len(required_packages)} required packages installed", style="green")
        return True
    else:
        console.print(f"  ✗ Missing packages: {', '.join(missing)}", style="red")
        console.print(f"  → Run: pip install {' '.join(missing)}", style="yellow")
        return False


def check_tts():
    """Check if macOS Text-to-Speech is available."""
    console.print("\n[bold cyan]Checking macOS Text-to-Speech...[/bold cyan]")
    try:
        result = subprocess.run(
            ["say", "-v", "?"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and "Daniel" in result.stdout:
            console.print("  ✓ macOS TTS is available", style="green")
            console.print("  ✓ Daniel voice is available", style="green")
            return True
        else:
            console.print("  ⚠ macOS TTS available but Daniel voice not found", style="yellow")
            return True
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        console.print(f"  ✗ macOS TTS not available: {e}", style="red")
        return False


def check_env_file():
    """Check if .env file exists and is properly configured."""
    console.print("\n[bold cyan]Checking Environment Configuration...[/bold cyan]")
    env_path = Path(".env")
    
    if not env_path.exists():
        console.print("  ✗ .env file not found", style="red")
        return False
    
    with open(env_path, 'r') as f:
        env_content = f.read()
    
    required_vars = [
        "OLLAMA_URL",
        "OLLAMA_MODEL",
        "COMFYUI_URL",
        "FFMPEG_PATH",
        "WHISPER_MODEL",
        "SAY_VOICE"
    ]
    
    missing_vars = [var for var in required_vars if var not in env_content]
    
    if not missing_vars:
        console.print(f"  ✓ .env file configured with all {len(required_vars)} variables", style="green")
        return True
    else:
        console.print(f"  ✗ Missing variables: {', '.join(missing_vars)}", style="red")
        return False


def check_directories():
    """Check if all required directories exist."""
    console.print("\n[bold cyan]Checking Project Directories...[/bold cyan]")
    
    required_dirs = [
        "data/books",
        "data/text",
        "data/chunks",
        "data/chunk_summaries",
        "data/book_summaries",
        "data/scripts",
        "data/scene_plans",
        "data/images",
        "data/audio",
        "data/subtitles",
        "data/videos",
        "data/logs",
        "data/manifests",
        "models/whisper"
    ]
    
    missing_dirs = [d for d in required_dirs if not Path(d).exists()]
    
    if not missing_dirs:
        console.print(f"  ✓ All {len(required_dirs)} required directories exist", style="green")
        return True
    else:
        console.print(f"  ✗ Missing directories: {len(missing_dirs)}", style="red")
        for d in missing_dirs:
            console.print(f"    - {d}", style="red")
        return False


def main():
    """Run all health checks and display summary."""
    console.print("\n[bold blue]═══════════════════════════════════════════════════[/bold blue]")
    console.print("[bold blue]  Book → Video Pipeline Environment Check[/bold blue]")
    console.print("[bold blue]═══════════════════════════════════════════════════[/bold blue]")
    
    # Run all checks
    checks = {
        "Python Dependencies": check_python_deps(),
        "Ollama + Mistral": check_ollama(),
        "ComfyUI": check_comfyui(),
        "FFmpeg": check_ffmpeg(),
        "Whisper": check_whisper(),
        "macOS TTS": check_tts(),
        "Environment Config": check_env_file(),
        "Project Directories": check_directories()
    }
    
    # Display summary table
    console.print("\n[bold cyan]Summary:[/bold cyan]")
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Component", style="cyan", no_wrap=True)
    table.add_column("Status", justify="center")
    
    for component, status in checks.items():
        status_str = "✓ PASS" if status else "✗ FAIL"
        status_style = "green" if status else "red"
        table.add_row(component, f"[{status_style}]{status_str}[/{status_style}]")
    
    console.print(table)
    
    # Final verdict
    all_passed = all(checks.values())
    console.print()
    if all_passed:
        console.print("[bold green]✓ All checks passed! Environment is ready.[/bold green]")
        console.print("\n[bold cyan]Next steps:[/bold cyan]")
        console.print("  1. Download an SDXL model to ComfyUI/models/checkpoints/")
        console.print("  2. Start ComfyUI: cd ComfyUI && python main.py")
        console.print("  3. Run the pipeline!")
        return 0
    else:
        failed = sum(1 for v in checks.values() if not v)
        console.print(f"[bold red]✗ {failed}/{len(checks)} checks failed. See above for details.[/bold red]")
        return 1


if __name__ == "__main__":
    sys.exit(main())
