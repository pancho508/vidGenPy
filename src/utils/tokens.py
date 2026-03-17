"""
Token utilities for text chunking.

Provides:
- Token counting
- Text chunking by token size
- Overlap logic
"""

import tiktoken
from typing import List
from .text import split_into_sentences


# Default encoding for token counting
DEFAULT_ENCODING = "cl100k_base"  # GPT-4/GPT-3.5-turbo encoding


def count_tokens(text: str, encoding_name: str = DEFAULT_ENCODING) -> int:
    """
    Count tokens in text using tiktoken.
    
    Args:
        text: Input text
        encoding_name: Tokenizer encoding to use
        
    Returns:
        Number of tokens
    """
    try:
        encoding = tiktoken.get_encoding(encoding_name)
        return len(encoding.encode(text))
    except Exception:
        # Fallback: rough approximation (1 token ≈ 4 chars)
        return len(text) // 4


def chunk_text_by_tokens(
    text: str,
    chunk_size: int = 1800,
    overlap: int = 150,
    encoding_name: str = DEFAULT_ENCODING
) -> List[str]:
    """
    Chunk text into token-bounded pieces with overlap.
    
    Strategy:
    - Split into sentences first
    - Combine sentences until approaching chunk_size
    - Avoid splitting sentences when possible
    - Add overlap from previous chunk
    
    Args:
        text: Input text
        chunk_size: Target tokens per chunk
        overlap: Overlap tokens between chunks
        encoding_name: Tokenizer encoding to use
        
    Returns:
        List of text chunks
    """
    try:
        encoding = tiktoken.get_encoding(encoding_name)
    except Exception:
        # Fallback to approximation if tiktoken fails
        return chunk_text_by_chars(text, chunk_size * 4, overlap * 4)
    
    # Split into sentences
    sentences = split_into_sentences(text)
    
    if not sentences:
        return []
    
    chunks = []
    current_chunk = []
    current_tokens = 0
    overlap_sentences = []
    overlap_tokens = 0
    
    for sentence in sentences:
        sentence_tokens = len(encoding.encode(sentence))
        
        # Check if adding this sentence would exceed chunk_size
        if current_tokens + sentence_tokens > chunk_size and current_chunk:
            # Save current chunk
            chunk_text = ' '.join(current_chunk)
            chunks.append(chunk_text)
            
            # Calculate overlap for next chunk
            overlap_sentences = []
            overlap_tokens = 0
            
            # Take sentences from end of current chunk for overlap
            for s in reversed(current_chunk):
                s_tokens = len(encoding.encode(s))
                if overlap_tokens + s_tokens <= overlap:
                    overlap_sentences.insert(0, s)
                    overlap_tokens += s_tokens
                else:
                    break
            
            # Start new chunk with overlap
            current_chunk = overlap_sentences.copy()
            current_tokens = overlap_tokens
        
        # Add sentence to current chunk
        current_chunk.append(sentence)
        current_tokens += sentence_tokens
    
    # Add final chunk if not empty
    if current_chunk:
        chunks.append(' '.join(current_chunk))
    
    return chunks


def chunk_text_by_chars(
    text: str,
    chunk_size: int = 7200,
    overlap: int = 600
) -> List[str]:
    """
    Fallback chunking by character count.
    
    Used when tiktoken is not available.
    
    Args:
        text: Input text
        chunk_size: Target characters per chunk
        overlap: Overlap characters between chunks
        
    Returns:
        List of text chunks
    """
    sentences = split_into_sentences(text)
    
    if not sentences:
        return []
    
    chunks = []
    current_chunk = []
    current_length = 0
    overlap_sentences = []
    overlap_length = 0
    
    for sentence in sentences:
        sentence_length = len(sentence)
        
        if current_length + sentence_length > chunk_size and current_chunk:
            # Save current chunk
            chunk_text = ' '.join(current_chunk)
            chunks.append(chunk_text)
            
            # Calculate overlap
            overlap_sentences = []
            overlap_length = 0
            
            for s in reversed(current_chunk):
                s_length = len(s)
                if overlap_length + s_length <= overlap:
                    overlap_sentences.insert(0, s)
                    overlap_length += s_length
                else:
                    break
            
            # Start new chunk with overlap
            current_chunk = overlap_sentences.copy()
            current_length = overlap_length
        
        current_chunk.append(sentence)
        current_length += sentence_length
    
    if current_chunk:
        chunks.append(' '.join(current_chunk))
    
    return chunks


def estimate_tokens(text: str) -> int:
    """
    Quick token estimation without loading tokenizer.
    
    Approximation: 1 token ≈ 4 characters
    
    Args:
        text: Input text
        
    Returns:
        Estimated token count
    """
    return len(text) // 4


def get_chunk_metadata(chunks: List[str], encoding_name: str = DEFAULT_ENCODING) -> dict:
    """
    Get metadata about chunks.
    
    Args:
        chunks: List of text chunks
        encoding_name: Tokenizer encoding to use
        
    Returns:
        Dict with chunk statistics
    """
    total_text = ' '.join(chunks)
    
    return {
        'chunk_count': len(chunks),
        'total_tokens': count_tokens(total_text, encoding_name),
        'total_chars': len(total_text),
        'avg_tokens_per_chunk': count_tokens(total_text, encoding_name) / len(chunks) if chunks else 0,
        'avg_chars_per_chunk': len(total_text) / len(chunks) if chunks else 0
    }
