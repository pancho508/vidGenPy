#!/usr/bin/env python3
"""
STAGE 8: Generate Audio

Goal:
    Generate narration audio from the video script using macOS `say`.

Inputs:
    - data/scripts/{book_id}.script.txt

Outputs:
    - data/audio/{book_id}.aiff
    - data/audio/{book_id}.wav

Usage:
    python pipeline/08_generate_audio.py --book <book_id>
    python pipeline/08_generate_audio.py --all
"""

import argparse
import os
import re
import sys
import time
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import (
    ensure_dir,
    get_book_id,
    list_books,
    read_text,
    file_exists,
    get_data_dir,
    setup_logger,
    run_command
)


def clean_script_for_tts(script_text):
    """Clean script text for text-to-speech"""
    
    # Remove markdown headers (# Title)
    text = re.sub(r'^#+\s+.*$', '', script_text, flags=re.MULTILINE)
    
    # Remove audio cues in brackets [Opening Music], [Transition Music], etc.
    text = re.sub(r'\[.*?\]', '', text)
    
    # Remove voiceover markers (Voiceover)
    text = re.sub(r'\(Voiceover\)\s*', '', text, flags=re.IGNORECASE)
    
    # Remove multiple blank lines
    text = re.sub(r'\n\s*\n', '\n\n', text)
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def generate_audio(book_id, force, logger):
    """Generate audio narration for a book"""
    data_dir = get_data_dir()
    
    # Input
    script_path = data_dir / "scripts" / f"{book_id}.script.txt"
    
    # Output
    output_dir = data_dir / "audio"
    ensure_dir(output_dir)
    
    aiff_path = output_dir / f"{book_id}.aiff"
    wav_path = output_dir / f"{book_id}.wav"
    
    # Skip if exists
    if file_exists(wav_path) and not force:
        logger.info(f"✓ Audio already exists: {wav_path.name}")
        return True
    
    # Check input
    if not file_exists(script_path):
        logger.error(f"✗ Script not found: {script_path}")
        logger.error("   Run: python pipeline/05_generate_script.py first")
        return False
    
    # Read script
    logger.info(f"Reading script: {script_path.name}")
    script_text = read_text(str(script_path))
    
    if not script_text:
        logger.error("✗ Script is empty")
        return False
    
    # Clean script for TTS
    clean_text = clean_script_for_tts(script_text)
    word_count = len(clean_text.split())
    logger.info(f"Script: {word_count} words (after cleaning)")
    
    # Get TTS voice from env
    voice = os.getenv("SAY_VOICE", "Daniel")
    logger.info(f"Using voice: {voice}")
    
    # Generate AIFF using `say`
    logger.info("Generating narration audio...")
    
    # Create a temp file for the cleaned script
    temp_script = output_dir / f"{book_id}_temp.txt"
    with open(temp_script, 'w', encoding='utf-8') as f:
        f.write(clean_text)
    
    # Run `say` command
    say_cmd = [
        "say",
        "-v", voice,
        "-o", str(aiff_path),
        "--file-format=AIFF",
        "-f", str(temp_script)
    ]
    
    returncode, stdout, stderr = run_command(say_cmd, timeout=300, check=False)
    
    # Clean up temp file
    temp_script.unlink(missing_ok=True)
    
    if returncode != 0:
        logger.error("✗ Failed to generate audio with `say`")
        if stderr:
            logger.error(f"   Error: {stderr}")
        return False
    
    # Check AIFF was created
    if not file_exists(aiff_path):
        logger.error("✗ AIFF file was not created")
        return False
    
    # Get file size
    aiff_size = aiff_path.stat().st_size
    logger.info(f"✓ Generated AIFF: {aiff_size / 1024 / 1024:.1f} MB")
    
    # Convert to WAV using ffmpeg
    logger.info("Converting to WAV...")
    
    ffmpeg_path = os.getenv("FFMPEG_PATH", "ffmpeg")
    
    ffmpeg_cmd = [
        ffmpeg_path,
        "-y",  # Overwrite output
        "-i", str(aiff_path),
        "-acodec", "pcm_s16le",  # Standard WAV codec
        "-ar", "44100",  # Sample rate
        str(wav_path)
    ]
    
    returncode, stdout, stderr = run_command(ffmpeg_cmd, timeout=60, check=False)
    
    if returncode != 0:
        logger.error("✗ Failed to convert to WAV")
        if stderr:
            logger.error(f"   Error: {stderr}")
        return False
    
    # Check WAV was created
    if not file_exists(wav_path):
        logger.error("✗ WAV file was not created")
        return False
    
    wav_size = wav_path.stat().st_size
    logger.info(f"✓ Generated WAV: {wav_size / 1024 / 1024:.1f} MB")
    
    # Get audio duration using ffprobe
    ffprobe_cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(wav_path)
    ]
    
    returncode, duration_str, _ = run_command(ffprobe_cmd, timeout=10, check=False)
    
    if returncode == 0 and duration_str:
        try:
            duration = float(duration_str.strip())
            minutes = int(duration // 60)
            seconds = int(duration % 60)
            logger.info(f"✓ Audio duration: {minutes}m {seconds}s")
        except ValueError:
            pass
    
    logger.info(f"✓ Saved audio to: {wav_path.name}")
    
    return True


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Stage 8: Generate narration audio"
    )
    parser.add_argument(
        "--book",
        type=str,
        help="Book ID to process"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all books"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force regeneration even if output exists"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    # Setup logger
    log_level = "DEBUG" if args.verbose else "INFO"
    logger = setup_logger(
        "08_generate_audio",
        log_level=log_level
    )
    
    logger.info("=" * 60)
    logger.info("STAGE: Generate Audio")
    logger.info(f"TIME: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)
    
    # Get book list
    if args.all:
        books = list_books()
        if not books:
            logger.error("No books found in data/books/")
            sys.exit(1)
        book_ids = [get_book_id(book) for book in books]
    elif args.book:
        book_ids = [args.book]
    else:
        parser.print_help()
        sys.exit(1)
    
    # Process each book
    success_count = 0
    start_time = time.time()
    
    for book_id in book_ids:
        logger.info("")
        logger.info("=" * 60)
        logger.info(f"Book: {book_id}")
        logger.info("=" * 60)
        
        if generate_audio(book_id, args.force, logger):
            success_count += 1
    
    # Summary
    elapsed = time.time() - start_time
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    logger.info("-" * 60)
    logger.info(f"Generate Audio COMPLETED (took {elapsed:.1f}s)")
    logger.info("-" * 60)
    
    sys.exit(0 if success_count == len(book_ids) else 1)


if __name__ == "__main__":
    main()
