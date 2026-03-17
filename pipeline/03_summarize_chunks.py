#!/usr/bin/env python3
"""
Stage 3: Summarize Chunks

Summarize each chunk using local Ollama Mistral model.

Usage:
    python pipeline/03_summarize_chunks.py --book <book_id>
    python pipeline/03_summarize_chunks.py --all
    python pipeline/03_summarize_chunks.py --book <book_id> --force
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


def call_ollama(prompt: str, logger, timeout: int = 120) -> str:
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


def summarize_chunk(chunk_text: str, logger) -> str:
    """
    Summarize a single chunk.
    
    Args:
        chunk_text: Chunk text to summarize
        logger: Logger instance
        
    Returns:
        Summary text
    """
    template = load_prompt_template('chunk_summary')
    prompt = template.replace('{chunk_text}', chunk_text)
    
    return call_ollama(prompt, logger)


def summarize_chunks(book_id: str, force: bool, logger) -> bool:
    """
    Summarize all chunks for a book.
    
    Args:
        book_id: Book identifier
        force: Force re-summarization even if output exists
        logger: Logger instance
        
    Returns:
        True if successful
    """
    # Input directory
    chunks_dir = get_data_dir('chunks') / book_id
    
    if not chunks_dir.exists():
        logger.error(f"Chunks directory not found: {chunks_dir}")
        logger.info("Run 02_chunk_text.py first")
        return False
    
    # Get list of chunks
    chunk_files = sorted(chunks_dir.glob('chunk_*.txt'))
    
    if not chunk_files:
        logger.error(f"No chunk files found in: {chunks_dir}")
        return False
    
    logger.info(f"Found {len(chunk_files)} chunks to summarize")
    
    # Output directory
    summaries_dir = get_data_dir('chunk_summaries') / book_id
    summaries_dir.mkdir(parents=True, exist_ok=True)
    
    # Process each chunk
    success_count = 0
    skipped_count = 0
    
    for chunk_file in chunk_files:
        chunk_name = chunk_file.stem  # e.g., "chunk_0001"
        summary_path = summaries_dir / f"{chunk_name}.summary.txt"
        
        # Skip if already exists
        if file_exists(summary_path) and not force:
            logger.debug(f"Summary exists: {chunk_name}")
            skipped_count += 1
            continue
        
        logger.info(f"Summarizing: {chunk_name}")
        
        try:
            # Read chunk
            chunk_text = read_text(chunk_file)
            
            # Summarize
            summary = summarize_chunk(chunk_text, logger)
            
            if not summary:
                logger.warning(f"Empty summary for {chunk_name}")
                continue
            
            # Write summary
            write_text(summary_path, summary)
            logger.info(f"✓ Saved summary: {chunk_name}")
            success_count += 1
            
        except Exception as e:
            logger.error(f"Failed to summarize {chunk_name}: {e}", exc_info=True)
            continue
    
    total_expected = len(chunk_files)
    logger.info(f"\n✓ Summarized: {success_count} new chunks")
    logger.info(f"✓ Skipped: {skipped_count} existing summaries")
    logger.info(f"✓ Total: {success_count + skipped_count}/{total_expected}")
    
    return (success_count + skipped_count) == total_expected


def main():
    parser = argparse.ArgumentParser(
        description="Stage 3: Summarize chunks with Ollama"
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
        help='Force re-summarization even if output exists'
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
    logger = setup_logger("summarize_chunks", log_level=log_level)
    
    log_stage_start(logger, "Summarize Chunks")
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
        
        if summarize_chunks(book_id, args.force, logger):
            success_count += 1
        else:
            logger.error(f"Failed to summarize chunks: {book_id}")
    
    # Summary
    elapsed = time.time() - start_time
    logger.info(f"\n{'=' * 60}")
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    log_stage_end(logger, "Summarize Chunks", success=(success_count == len(book_ids)), elapsed_seconds=elapsed)
    
    return 0 if success_count == len(book_ids) else 1


if __name__ == "__main__":
    sys.exit(main())
