"""
Text utilities for the book-to-video pipeline.

Provides:
- Text normalization
- Word counting
- Sentence splitting
- Safe truncation
"""

import re
from typing import List


def normalize_whitespace(text: str) -> str:
    """
    Normalize whitespace in text.
    
    - Convert all whitespace to spaces
    - Collapse multiple spaces into one
    - Preserve paragraph breaks (double newlines)
    - Strip leading/trailing whitespace
    
    Args:
        text: Input text
        
    Returns:
        Normalized text
    """
    # Replace tabs and other whitespace with spaces
    text = re.sub(r'[\t\r\f\v]', ' ', text)
    
    # Preserve paragraph breaks (double newlines)
    paragraphs = text.split('\n\n')
    
    # Normalize each paragraph
    normalized_paragraphs = []
    for para in paragraphs:
        # Remove single newlines within paragraph
        para = para.replace('\n', ' ')
        # Collapse multiple spaces
        para = re.sub(r' +', ' ', para)
        # Strip whitespace
        para = para.strip()
        if para:  # Only keep non-empty paragraphs
            normalized_paragraphs.append(para)
    
    # Join with double newlines
    return '\n\n'.join(normalized_paragraphs)


def count_words(text: str) -> int:
    """
    Count words in text.
    
    Args:
        text: Input text
        
    Returns:
        Word count
    """
    # Split on whitespace and count non-empty strings
    words = text.split()
    return len(words)


def estimate_reading_time(text: str, words_per_minute: int = 150) -> float:
    """
    Estimate reading time in minutes.
    
    Args:
        text: Input text
        words_per_minute: Average reading speed (default 150 WPM)
        
    Returns:
        Estimated reading time in minutes
    """
    word_count = count_words(text)
    return word_count / words_per_minute


def split_into_sentences(text: str) -> List[str]:
    """
    Split text into sentences.
    
    Simple sentence splitter that handles common cases.
    Not perfect but good enough for MVP.
    
    Args:
        text: Input text
        
    Returns:
        List of sentences
    """
    # Split on sentence-ending punctuation followed by space
    # Handle common abbreviations (Mr., Dr., etc.)
    sentences = re.split(r'(?<![Mr|Mrs|Dr|Ms|Sr|Jr])(?<=[.!?])\s+', text)
    
    # Filter out empty strings and strip whitespace
    sentences = [s.strip() for s in sentences if s.strip()]
    
    return sentences


def split_into_paragraphs(text: str) -> List[str]:
    """
    Split text into paragraphs.
    
    Args:
        text: Input text
        
    Returns:
        List of paragraphs
    """
    paragraphs = text.split('\n\n')
    paragraphs = [p.strip() for p in paragraphs if p.strip()]
    return paragraphs


def truncate_to_words(text: str, max_words: int, suffix: str = "...") -> str:
    """
    Truncate text to a maximum number of words.
    
    Args:
        text: Input text
        max_words: Maximum number of words
        suffix: Suffix to add if truncated (default "...")
        
    Returns:
        Truncated text
    """
    words = text.split()
    if len(words) <= max_words:
        return text
    
    truncated = ' '.join(words[:max_words])
    return truncated + suffix


def truncate_to_chars(text: str, max_chars: int, suffix: str = "...", word_boundary: bool = True) -> str:
    """
    Truncate text to a maximum number of characters.
    
    Args:
        text: Input text
        max_chars: Maximum number of characters
        suffix: Suffix to add if truncated
        word_boundary: If True, truncate at word boundary
        
    Returns:
        Truncated text
    """
    if len(text) <= max_chars:
        return text
    
    # Account for suffix length
    max_chars -= len(suffix)
    
    if word_boundary:
        # Find last space before max_chars
        truncate_point = text[:max_chars].rfind(' ')
        if truncate_point == -1:
            truncate_point = max_chars
    else:
        truncate_point = max_chars
    
    return text[:truncate_point] + suffix


def remove_extra_newlines(text: str, max_consecutive: int = 2) -> str:
    """
    Remove excessive consecutive newlines.
    
    Args:
        text: Input text
        max_consecutive: Maximum consecutive newlines to keep
        
    Returns:
        Text with reduced newlines
    """
    # Replace 3+ newlines with max_consecutive newlines
    replacement = '\n' * max_consecutive
    pattern = r'\n{' + str(max_consecutive + 1) + r',}'
    return re.sub(pattern, replacement, text)


def clean_text_for_tts(text: str) -> str:
    """
    Clean text for text-to-speech.
    
    - Remove markdown headers
    - Remove excessive punctuation
    - Normalize quotes
    
    Args:
        text: Input text
        
    Returns:
        Cleaned text suitable for TTS
    """
    # Remove markdown headers
    text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
    
    # Normalize quotes
    text = text.replace('"', '"').replace('"', '"')
    text = text.replace(''', "'").replace(''', "'")
    
    # Remove multiple punctuation marks
    text = re.sub(r'([.!?]){2,}', r'\1', text)
    
    # Remove asterisks (markdown bold/italic)
    text = re.sub(r'\*+', '', text)
    
    return text


def extract_title(text: str, max_length: int = 100) -> str:
    """
    Extract a title from the beginning of text.
    
    Takes the first non-empty line or first sentence.
    
    Args:
        text: Input text
        max_length: Maximum title length
        
    Returns:
        Extracted title
    """
    lines = text.strip().split('\n')
    for line in lines:
        line = line.strip()
        if line:
            # Remove markdown headers if present
            line = re.sub(r'^#+\s+', '', line)
            return truncate_to_chars(line, max_length, suffix='', word_boundary=True)
    
    # Fallback: use first sentence
    sentences = split_into_sentences(text)
    if sentences:
        return truncate_to_chars(sentences[0], max_length, suffix='', word_boundary=True)
    
    return "Untitled"
