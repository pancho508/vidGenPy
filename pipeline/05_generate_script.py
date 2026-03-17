#!/usr/bin/env python3
"""
Stage 5: Generate Video Script

Create a narration-ready video script from the book summary.

Usage:
    python pipeline/05_generate_script.py --book <book_id>
    python pipeline/05_generate_script.py --all
    python pipeline/05_generate_script.py --book <book_id> --force
"""

import argparse
import sys
from pathlib import Path
import time
import os
import yaml
from dotenv import load_dotenv
import requests

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import (
    setup_logger,
    log_stage_start,
    log_stage_end,
    list_books,
    find_book,
    read_text,
    write_text,
    file_exists,
    get_data_dir,
    get_project_root,
    count_words
)

# Load environment
load_dotenv()


def load_settings():
    """Load pipeline settings."""
    settings_path = get_project_root() / "config" / "settings.yaml"
    with open(settings_path, 'r') as f:
        return yaml.safe_load(f)


def load_prompt_template(template_name: str) -> str:
    """Load a prompt template."""
    template_path = get_project_root() / "config" / "prompts" / f"{template_name}.txt"
    return read_text(template_path)


def call_ollama(prompt: str, logger, timeout: int = 180) -> str:
    """
    Call Ollama API with a prompt.
    
    Args:
        prompt: Prompt to send
        logger: Logger instance
        timeout: Request timeout in seconds
        
    Returns:
        Generated text
    """
    ollama_url = os.getenv('OLLAMA_URL', 'http://localhost:11434')
    model = os.getenv('OLLAMA_MODEL', 'mistral')
    
    api_url = f"{ollama_url}/api/generate"
    
    payload = {
        'model': model,
        'prompt': prompt,
        'stream': False,
        'options': {
            'num_predict': 4000,  # Allow longer responses for 2000-word scripts
            'temperature': 0.8     # More creative for engaging narration
        }
    }
    
    try:
        logger.debug(f"Calling Ollama at {api_url}")
        response = requests.post(api_url, json=payload, timeout=timeout)
        response.raise_for_status()
        
        result = response.json()
        return result.get('response', '').strip()
        
    except requests.exceptions.Timeout:
        logger.error(f"Ollama request timed out after {timeout}s")
        raise
    except requests.exceptions.RequestException as e:
        logger.error(f"Ollama request failed: {e}")
        raise


def generate_script(book_id: str, force: bool, logger) -> bool:
    """
    Generate a video script from book summary.
    
    Args:
        book_id: Book identifier
        force: Force re-generation even if output exists
        logger: Logger instance
        
    Returns:
        True if successful
    """
    # Input path
    summary_path = get_data_dir('book_summaries') / f"{book_id}.summary.txt"
    
    if not file_exists(summary_path):
        logger.error(f"Book summary not found: {summary_path}")
        logger.info("Run 04_reduce_summaries.py first")
        return False
    
    # Output path
    output_path = get_data_dir('scripts') / f"{book_id}.script.txt"
    
    # Skip if already exists
    if file_exists(output_path) and not force:
        logger.info(f"Script already exists: {output_path}")
        logger.info("Use --force to re-generate")
        return True
    
    try:
        # Read book summary
        logger.info(f"Reading summary from: {summary_path}")
        book_summary = read_text(summary_path)
        
        # Load settings
        settings = load_settings()
        target_words = settings.get('target_script_words', 1400)
        
        # Load script generation prompt
        template = load_prompt_template('video_script')
        prompt = template.replace('{book_summary}', book_summary)
        
        # Call Ollama to generate script
        logger.info(f"Generating script (target: ~{target_words} words)...")
        script = call_ollama(prompt, logger, timeout=180)
        
        if not script:
            logger.error("Empty script generated")
            return False
        
        # Write script
        write_text(output_path, script)
        
        # Log stats
        word_count = count_words(script)
        char_count = len(script)
        
        logger.info(f"✓ Script generated: {word_count} words ({char_count} characters)")
        logger.info(f"✓ Target was: {target_words} words")
        
        # Validate length
        if word_count < target_words * 0.75:  # Less than 75% of target
            logger.warning(f"⚠ Script is only {word_count}/{target_words} words ({word_count*100//target_words}% of target)")
            logger.warning("  Consider using --force to regenerate with a more detailed summary")
        elif word_count < target_words * 0.9:  # Less than 90% of target
            logger.warning(f"⚠ Script is a bit short: {word_count}/{target_words} words")
        
        logger.info(f"✓ Saved to: {output_path}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to generate script: {e}", exc_info=True)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Stage 5: Generate video script from book summary"
    )
    parser.add_argument(
        '--book',
        type=str,
        help='Book ID to process'
    )
    parser.add_argument(
        '--all',
        action='store_true',
        help='Process all books'
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Force re-generation even if output exists'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Verbose logging'
    )
    
    args = parser.parse_args()
    
    # Validation
    if not args.book and not args.all:
        parser.error("Must specify either --book or --all")
    
    # Setup logging
    log_level = "DEBUG" if args.verbose else "INFO"
    logger = setup_logger("generate_script", log_level=log_level)
    
    log_stage_start(logger, "Generate Script")
    start_time = time.time()
    
    # Check Ollama connectivity
    try:
        ollama_url = os.getenv('OLLAMA_URL', 'http://localhost:11434')
        response = requests.get(f"{ollama_url}/api/tags", timeout=5)
        response.raise_for_status()
        logger.info(f"✓ Ollama is accessible at {ollama_url}")
    except Exception as e:
        logger.error(f"Cannot connect to Ollama: {e}")
        logger.error("Make sure Ollama is running: brew services start ollama")
        return 1
    
    # Get books to process
    if args.all:
        books = list_books()
        if not books:
            logger.error("No books found in data/books/")
            return 1
        book_ids = [b['book_id'] for b in books]
        logger.info(f"Processing {len(book_ids)} book(s)")
    else:
        book = find_book(args.book)
        if not book:
            logger.error(f"Book not found: {args.book}")
            return 1
        book_ids = [args.book]
    
    # Process each book
    success_count = 0
    for book_id in book_ids:
        logger.info(f"\n{'=' * 60}")
        logger.info(f"Book: {book_id}")
        logger.info(f"{'=' * 60}")
        
        if generate_script(book_id, args.force, logger):
            success_count += 1
        else:
            logger.error(f"Failed to generate script: {book_id}")
    
    # Summary
    elapsed = time.time() - start_time
    logger.info(f"\n{'=' * 60}")
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    log_stage_end(logger, "Generate Script", success=(success_count == len(book_ids)), elapsed_seconds=elapsed)
    
    return 0 if success_count == len(book_ids) else 1


if __name__ == "__main__":
    sys.exit(main())
