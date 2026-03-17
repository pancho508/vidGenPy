#!/usr/bin/env python3
"""
Stage 2: Chunk Text

Split book text into token-bounded chunks for LLM summarization.

Usage:
    python pipeline/02_chunk_text.py --book <book_id>
    python pipeline/02_chunk_text.py --all
    python pipeline/02_chunk_text.py --book <book_id> --force
"""

import argparse
import sys
from pathlib import Path
import time
import yaml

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
    write_json,
    file_exists,
    get_data_dir,
    get_project_root,
    chunk_text_by_tokens,
    count_tokens
)


def load_settings():
    """Load pipeline settings."""
    settings_path = get_project_root() / "config" / "settings.yaml"
    with open(settings_path, 'r') as f:
        return yaml.safe_load(f)


def chunk_book(book_id: str, force: bool, logger) -> bool:
    """
    Chunk a book's text.
    
    Args:
        book_id: Book identifier
        force: Force re-chunking even if output exists
        logger: Logger instance
        
    Returns:
        True if successful
    """
    # Input path
    text_path = get_data_dir('text') / f"{book_id}.txt"
    
    if not file_exists(text_path):
        logger.error(f"Text file not found: {text_path}")
        logger.info("Run 01_extract_text.py first")
        return False
    
    # Output directory
    chunks_dir = get_data_dir('chunks') / book_id
    index_path = chunks_dir / "index.json"
    
    # Skip if already exists
    if file_exists(index_path) and not force:
        logger.info(f"Chunks already exist: {chunks_dir}")
        logger.info("Use --force to re-chunk")
        return True
    
    logger.info(f"Reading text from: {text_path}")
    text = read_text(text_path)
    
    # Load settings
    settings = load_settings()
    chunk_size = settings.get('chunk_token_size', 1800)
    overlap = settings.get('chunk_overlap_tokens', 150)
    
    logger.info(f"Chunking with {chunk_size} tokens per chunk, {overlap} token overlap")
    
    try:
        # Create chunks
        chunks = chunk_text_by_tokens(text, chunk_size=chunk_size, overlap=overlap)
        
        if not chunks:
            logger.error("No chunks generated")
            return False
        
        logger.info(f"Generated {len(chunks)} chunks")
        
        # Clear existing chunks if force
        if force and chunks_dir.exists():
            import shutil
            shutil.rmtree(chunks_dir)
        
        # Ensure directory exists
        chunks_dir.mkdir(parents=True, exist_ok=True)
        
        # Write chunks
        for i, chunk in enumerate(chunks, 1):
            chunk_path = chunks_dir / f"chunk_{i:04d}.txt"
            write_text(chunk_path, chunk)
            
            if i <= 3 or i == len(chunks):  # Log first 3 and last
                tokens = count_tokens(chunk)
                logger.debug(f"Chunk {i:04d}: {tokens} tokens")
        
        # Write index metadata
        index_data = {
            'book_id': book_id,
            'chunk_count': len(chunks),
            'chunk_token_size': chunk_size,
            'overlap_tokens': overlap,
            'total_tokens': count_tokens(text)
        }
        write_json(index_path, index_data)
        
        logger.info(f"✓ Saved {len(chunks)} chunks to: {chunks_dir}")
        logger.info(f"✓ Total tokens: {index_data['total_tokens']:,}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to chunk text: {e}", exc_info=True)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Stage 2: Chunk text into token-bounded pieces"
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
        help='Force re-chunking even if output exists'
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
    logger = setup_logger("chunk_text", log_level=log_level)
    
    log_stage_start(logger, "Chunk Text")
    start_time = time.time()
    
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
        
        if chunk_book(book_id, args.force, logger):
            success_count += 1
        else:
            logger.error(f"Failed to chunk: {book_id}")
    
    # Summary
    elapsed = time.time() - start_time
    logger.info(f"\n{'=' * 60}")
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    log_stage_end(logger, "Chunk Text", success=(success_count == len(book_ids)), elapsed_seconds=elapsed)
    
    return 0 if success_count == len(book_ids) else 1


if __name__ == "__main__":
    sys.exit(main())
