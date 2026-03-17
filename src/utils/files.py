"""
File utilities for the book-to-video pipeline.

Handles:
- Directory management
- Book discovery
- Book ID normalization
- File I/O operations
- JSON operations
"""

import json
import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional


def ensure_dir(path: str | Path) -> Path:
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        path: Directory path to ensure exists
        
    Returns:
        Path object for the directory
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_book_id(filename: str) -> str:
    """
    Derive a stable book ID from a filename.
    
    Rules:
    - lowercase
    - replace spaces with underscores
    - remove special characters except _ and -
    - remove file extension
    
    Args:
        filename: Original book filename
        
    Returns:
        Normalized book ID
        
    Examples:
        >>> get_book_id("Maps of Meaning.epub")
        'maps_of_meaning'
        >>> get_book_id("metamorphosis_kafka, franz.epub")
        'metamorphosis_kafka_franz'
    """
    # Remove extension
    name = Path(filename).stem
    
    # Convert to lowercase
    name = name.lower()
    
    # Replace spaces and commas with underscores
    name = name.replace(' ', '_').replace(',', '')
    
    # Remove special characters except _ and -
    name = re.sub(r'[^a-z0-9_\-]', '', name)
    
    # Collapse multiple underscores
    name = re.sub(r'_+', '_', name)
    
    # Remove leading/trailing underscores
    name = name.strip('_')
    
    return name


def list_books(books_dir: str | Path = "data/books") -> List[Dict[str, str]]:
    """
    List all books in the books directory.
    
    Args:
        books_dir: Path to books directory
        
    Returns:
        List of dicts with 'filename', 'book_id', 'format', 'full_path'
    """
    books_dir = Path(books_dir)
    
    if not books_dir.exists():
        return []
    
    books = []
    supported_formats = {'.epub', '.pdf', '.txt'}
    
    for file_path in books_dir.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in supported_formats:
            books.append({
                'filename': file_path.name,
                'book_id': get_book_id(file_path.name),
                'format': file_path.suffix.lstrip('.').lower(),
                'full_path': str(file_path.absolute())
            })
    
    return sorted(books, key=lambda x: x['book_id'])


def find_book(book_id: str, books_dir: str | Path = "data/books") -> Optional[Dict[str, str]]:
    """
    Find a book by its ID.
    
    Args:
        book_id: Book identifier
        books_dir: Path to books directory
        
    Returns:
        Book info dict or None if not found
    """
    books = list_books(books_dir)
    for book in books:
        if book['book_id'] == book_id:
            return book
    return None


def read_text(file_path: str | Path) -> str:
    """
    Read a text file.
    
    Args:
        file_path: Path to text file
        
    Returns:
        File contents as string
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()


def write_text(file_path: str | Path, content: str) -> None:
    """
    Write text to a file, creating parent directories if needed.
    
    Args:
        file_path: Path to write to
        content: Text content to write
    """
    file_path = Path(file_path)
    ensure_dir(file_path.parent)
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)


def read_json(file_path: str | Path) -> Any:
    """
    Read JSON from a file.
    
    Args:
        file_path: Path to JSON file
        
    Returns:
        Parsed JSON data
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def write_json(file_path: str | Path, data: Any, indent: int = 2) -> None:
    """
    Write data to a JSON file, creating parent directories if needed.
    
    Args:
        file_path: Path to write to
        data: Data to serialize as JSON
        indent: JSON indentation (default 2)
    """
    file_path = Path(file_path)
    ensure_dir(file_path.parent)
    
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)


def file_exists(file_path: str | Path) -> bool:
    """
    Check if a file exists.
    
    Args:
        file_path: Path to check
        
    Returns:
        True if file exists
    """
    return Path(file_path).exists()


def get_file_size(file_path: str | Path) -> int:
    """
    Get file size in bytes.
    
    Args:
        file_path: Path to file
        
    Returns:
        File size in bytes
    """
    return Path(file_path).stat().st_size


def get_project_root() -> Path:
    """
    Get the project root directory.
    
    Returns:
        Path to project root
    """
    # Assume this file is in src/utils/, so go up 2 levels
    return Path(__file__).parent.parent.parent


def get_data_dir(subdir: str = "") -> Path:
    """
    Get path to a data subdirectory.
    
    Args:
        subdir: Subdirectory name (e.g., 'books', 'text', 'chunks')
        
    Returns:
        Path to data subdirectory
    """
    root = get_project_root()
    if subdir:
        return root / "data" / subdir
    return root / "data"
