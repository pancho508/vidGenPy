"""Utility modules for the pipeline."""

from .files import (
    ensure_dir,
    get_book_id,
    list_books,
    find_book,
    read_text,
    write_text,
    read_json,
    write_json,
    file_exists,
    get_data_dir,
    get_project_root
)

from .logging import (
    setup_logger,
    get_logger,
    log_stage_start,
    log_stage_end
)

from .process import (
    run_command,
    run_ffmpeg,
    run_whisper,
    run_say,
    check_command_exists
)

from .text import (
    normalize_whitespace,
    count_words,
    split_into_sentences,
    split_into_paragraphs,
    clean_text_for_tts
)

from .tokens import (
    count_tokens,
    chunk_text_by_tokens,
    estimate_tokens
)

__all__ = [
    # files
    'ensure_dir',
    'get_book_id',
    'list_books',
    'find_book',
    'read_text',
    'write_text',
    'read_json',
    'write_json',
    'file_exists',
    'get_data_dir',
    'get_project_root',
    # logging
    'setup_logger',
    'get_logger',
    'log_stage_start',
    'log_stage_end',
    # process
    'run_command',
    'run_ffmpeg',
    'run_whisper',
    'run_say',
    'check_command_exists',
    # text
    'normalize_whitespace',
    'count_words',
    'split_into_sentences',
    'split_into_paragraphs',
    'clean_text_for_tts',
    # tokens
    'count_tokens',
    'chunk_text_by_tokens',
    'estimate_tokens',
]
