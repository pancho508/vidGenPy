#!/usr/bin/env python3
"""
Stage 4: Reduce Summaries

Merge all chunk summaries into one coherent book-level summary.

Usage:
    python pipeline/04_reduce_summaries.py --book <book_id>
    python pipeline/04_reduce_summaries.py --all
    python pipeline/04_reduce_summaries.py --book <book_id> --force
"""

import argparse
import sys
from pathlib import Path
import time
import os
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
    get_project_root
)

# Load environment
load_dotenv()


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
        'stream': False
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


def reduce_summaries(book_id: str, force: bool, logger) -> bool:
    """
    Reduce chunk summaries into a book-level summary.
    
    Args:
        book_id: Book identifier
        force: Force re-reduction even if output exists
        logger: Logger instance
        
    Returns:
        True if successful
    """
    # Input directory
    summaries_dir = get_data_dir('chunk_summaries') / book_id
    
    if not summaries_dir.exists():
        logger.error(f"Summaries directory not found: {summaries_dir}")
        logger.info("Run 03_summarize_chunks.py first")
        return False
    
    # Get list of summaries
    summary_files = sorted(summaries_dir.glob('chunk_*.summary.txt'))
    
    if not summary_files:
        logger.error(f"No summary files found in: {summaries_dir}")
        return False
    
    logger.info(f"Found {len(summary_files)} chunk summaries")
    
    # Output path
    output_path = get_data_dir('book_summaries') / f"{book_id}.summary.txt"
    
    # Skip if already exists
    if file_exists(output_path) and not force:
        logger.info(f"Book summary already exists: {output_path}")
        logger.info("Use --force to re-reduce")
        return True
    
    try:
        # Read all summaries
        logger.info("Reading chunk summaries...")
        all_summaries = []
        for summary_file in summary_files:
            summary = read_text(summary_file)
            all_summaries.append(summary)
        
        # Combine summaries with separators
        combined = "\n\n---\n\n".join(all_summaries)
        
        logger.info(f"Combined summaries: {len(combined)} characters")
        
        # Load reduction prompt
        template = load_prompt_template('reduce_summary')
        prompt = template.replace('{summaries}', combined)
        
        # Call Ollama to reduce
        logger.info("Reducing summaries to book-level overview...")
        book_summary = call_ollama(prompt, logger, timeout=180)
        
        if not book_summary:
            logger.error("Empty book summary generated")
            return False
        
        # Write book summary
        write_text(output_path, book_summary)
        
        logger.info(f"✓ Book summary: {len(book_summary)} characters")
        logger.info(f"✓ Saved to: {output_path}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to reduce summaries: {e}", exc_info=True)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Stage 4: Reduce chunk summaries to book summary"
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
        help='Force re-reduction even if output exists'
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
    logger = setup_logger("reduce_summaries", log_level=log_level)
    
    log_stage_start(logger, "Reduce Summaries")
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
        
        if reduce_summaries(book_id, args.force, logger):
            success_count += 1
        else:
            logger.error(f"Failed to reduce summaries: {book_id}")
    
    # Summary
    elapsed = time.time() - start_time
    logger.info(f"\n{'=' * 60}")
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    log_stage_end(logger, "Reduce Summaries", success=(success_count == len(book_ids)), elapsed_seconds=elapsed)
    
    return 0 if success_count == len(book_ids) else 1


if __name__ == "__main__":
    sys.exit(main())
