#!/usr/bin/env python3
"""
Stage 1: Extract Text

Convert EPUB, PDF, or TXT books into normalized plain text files.

Usage:
    python pipeline/01_extract_text.py --book <book_id>
    python pipeline/01_extract_text.py --all
    python pipeline/01_extract_text.py --book <book_id> --force
"""

import argparse
import sys
from pathlib import Path
import time

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import (
    setup_logger,
    log_stage_start,
    log_stage_end,
    list_books,
    find_book,
    write_text,
    file_exists,
    get_data_dir,
    normalize_whitespace,
    count_words
)


def extract_from_epub(file_path: Path) -> str:
    """
    Extract text from EPUB file.
    
    Args:
        file_path: Path to EPUB file
        
    Returns:
        Extracted text
    """
    import ebooklib
    from ebooklib import epub
    from bs4 import BeautifulSoup
    
    book = epub.read_epub(str(file_path))
    
    chapters = []
    for item in book.get_items():
        if item.get_type() == ebooklib.ITEM_DOCUMENT:
            soup = BeautifulSoup(item.get_content(), 'html.parser')
            text = soup.get_text()
            if text.strip():
                chapters.append(text)
    
    full_text = '\n\n'.join(chapters)
    return normalize_whitespace(full_text)


def extract_from_pdf(file_path: Path) -> str:
    """
    Extract text from PDF file.
    
    Args:
        file_path: Path to PDF file
        
    Returns:
        Extracted text
    """
    from pypdf import PdfReader
    
    reader = PdfReader(str(file_path))
    
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text.strip():
            pages.append(text)
    
    full_text = '\n\n'.join(pages)
    return normalize_whitespace(full_text)


def extract_from_txt(file_path: Path) -> str:
    """
    Extract text from TXT file (just normalize it).
    
    Args:
        file_path: Path to TXT file
        
    Returns:
        Normalized text
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    return normalize_whitespace(text)


def extract_text(book_info: dict, force: bool, logger) -> bool:
    """
    Extract text from a book.
    
    Args:
        book_info: Book metadata dict
        force: Force re-extraction even if output exists
        logger: Logger instance
        
    Returns:
        True if successful
    """
    book_id = book_info['book_id']
    source_path = Path(book_info['full_path'])
    format_type = book_info['format']
    
    # Output path
    output_path = get_data_dir('text') / f"{book_id}.txt"
    
    # Skip if already exists
    if file_exists(output_path) and not force:
        logger.info(f"Text already extracted: {output_path}")
        logger.info("Use --force to re-extract")
        return True
    
    logger.info(f"Extracting text from: {source_path}")
    logger.info(f"Format: {format_type.upper()}")
    
    try:
        # Extract based on format
        if format_type == 'epub':
            text = extract_from_epub(source_path)
        elif format_type == 'pdf':
            text = extract_from_pdf(source_path)
        elif format_type == 'txt':
            text = extract_from_txt(source_path)
        else:
            logger.error(f"Unsupported format: {format_type}")
            return False
        
        # Write output
        write_text(output_path, text)
        
        # Log stats
        word_count = count_words(text)
        char_count = len(text)
        logger.info(f"✓ Extracted {word_count:,} words ({char_count:,} characters)")
        logger.info(f"✓ Saved to: {output_path}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to extract text: {e}", exc_info=True)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Stage 1: Extract text from books"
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
        help='Force re-extraction even if output exists'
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
    logger = setup_logger("extract_text", log_level=log_level)
    
    log_stage_start(logger, "Extract Text")
    start_time = time.time()
    
    # Get books to process
    if args.all:
        books = list_books()
        if not books:
            logger.error("No books found in data/books/")
            return 1
        logger.info(f"Processing {len(books)} book(s)")
    else:
        book = find_book(args.book)
        if not book:
            logger.error(f"Book not found: {args.book}")
            logger.info("Available books:")
            for b in list_books():
                logger.info(f"  - {b['book_id']} ({b['filename']})")
            return 1
        books = [book]
    
    # Process each book
    success_count = 0
    for book_info in books:
        logger.info(f"\n{'=' * 60}")
        logger.info(f"Book: {book_info['book_id']}")
        logger.info(f"File: {book_info['filename']}")
        logger.info(f"{'=' * 60}")
        
        if extract_text(book_info, args.force, logger):
            success_count += 1
        else:
            logger.error(f"Failed to extract: {book_info['book_id']}")
    
    # Summary
    elapsed = time.time() - start_time
    logger.info(f"\n{'=' * 60}")
    logger.info(f"Processed: {success_count}/{len(books)} books")
    log_stage_end(logger, "Extract Text", success=(success_count == len(books)), elapsed_seconds=elapsed)
    
    return 0 if success_count == len(books) else 1


if __name__ == "__main__":
    sys.exit(main())
