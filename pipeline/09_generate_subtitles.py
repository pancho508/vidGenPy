#!/usr/bin/env python3
"""
STAGE 9: Generate Subtitles

Goal:
    Generate subtitles from narration audio using whisper.cpp.

Inputs:
    - data/audio/{book_id}.wav

Outputs:
    - data/subtitles/{book_id}.srt

Usage:
    python pipeline/09_generate_subtitles.py --book <book_id>
    python pipeline/09_generate_subtitles.py --all
"""

import argparse
import os
import sys
import time
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import (
    ensure_dir,
    get_book_id,
    list_books,
    file_exists,
    get_data_dir,
    setup_logger,
    run_command
)


def generate_subtitles(book_id, force, logger):
    """Generate subtitles from audio using whisper.cpp"""
    data_dir = get_data_dir()
    
    # Input
    audio_path = data_dir / "audio" / f"{book_id}.wav"
    
    # Output
    output_dir = data_dir / "subtitles"
    ensure_dir(output_dir)
    srt_path = output_dir / f"{book_id}.srt"
    
    # Skip if exists
    if file_exists(srt_path) and not force:
        logger.info(f"✓ Subtitles already exist: {srt_path.name}")
        return True
    
    # Check input
    if not file_exists(audio_path):
        logger.error(f"✗ Audio not found: {audio_path}")
        logger.error("   Run: python pipeline/08_generate_audio.py first")
        return False
    
    # Get audio info
    audio_size = audio_path.stat().st_size
    logger.info(f"Audio: {audio_size / 1024 / 1024:.1f} MB")
    
    # Get whisper paths from env
    whisper_path = os.getenv("WHISPER_PATH", "whisper-cli")
    model_path = Path(__file__).parent.parent / "models" / "whisper" / "ggml-base.en.bin"
    
    # Check whisper model exists
    if not model_path.exists():
        logger.error(f"✗ Whisper model not found: {model_path}")
        logger.error("   Download: https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin")
        logger.error(f"   Save to: {model_path}")
        return False
    
    logger.info(f"Using Whisper model: {model_path.name}")
    logger.info("Generating subtitles (this may take a minute)...")
    
    # Run whisper-cli
    # Output format: -osrt generates SRT file
    # The output file will be named {input}.srt
    whisper_cmd = [
        whisper_path,
        "-m", str(model_path),
        "-f", str(audio_path),
        "-osrt",
        "-l", "en",  # Language: English
        "-t", "4"    # Use 4 threads
    ]
    
    returncode, stdout, stderr = run_command(whisper_cmd, timeout=300, check=False)
    
    if returncode != 0:
        logger.error("✗ Failed to generate subtitles")
        if stderr:
            logger.error(f"   Error: {stderr}")
        return False
    
    # whisper-cli creates the SRT file with .srt extension automatically
    # It places it in the same directory as the input WAV
    generated_srt = audio_path.parent / f"{book_id}.wav.srt"
    
    # Check if subtitle file was created
    if not generated_srt.exists():
        logger.error("✗ Subtitle file was not created")
        logger.info(f"   Expected: {generated_srt}")
        return False
    
    # Move to subtitles directory
    import shutil
    shutil.move(str(generated_srt), str(srt_path))
    
    # Get subtitle file info
    srt_size = srt_path.stat().st_size
    logger.info(f"✓ Generated subtitles: {srt_size / 1024:.1f} KB")
    
    # Count subtitle entries
    with open(srt_path, 'r', encoding='utf-8') as f:
        content = f.read()
        # Count subtitle blocks (each starts with a number)
        import re
        subtitle_count = len(re.findall(r'^\d+$', content, re.MULTILINE))
        logger.info(f"✓ Subtitle entries: {subtitle_count}")
    
    logger.info(f"✓ Saved to: {srt_path.name}")
    
    return True


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Stage 9: Generate subtitles from audio"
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
        "09_generate_subtitles",
        log_level=log_level
    )
    
    logger.info("=" * 60)
    logger.info("STAGE: Generate Subtitles")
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
        
        if generate_subtitles(book_id, args.force, logger):
            success_count += 1
    
    # Summary
    elapsed = time.time() - start_time
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    logger.info("-" * 60)
    logger.info(f"Generate Subtitles COMPLETED (took {elapsed:.1f}s)")
    logger.info("-" * 60)
    
    sys.exit(0 if success_count == len(book_ids) else 1)


if __name__ == "__main__":
    main()
