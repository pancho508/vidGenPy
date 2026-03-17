"""
Logging utilities for the book-to-video pipeline.

Provides:
- Standardized logger setup
- Per-book log context
- File + console logging
"""

import logging
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime


def setup_logger(
    name: str = "pipeline",
    log_level: str = "INFO",
    log_to_file: bool = True,
    log_to_console: bool = True,
    log_file: Optional[str | Path] = None,
    book_id: Optional[str] = None
) -> logging.Logger:
    """
    Set up a logger with file and/or console handlers.
    
    Args:
        name: Logger name
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_to_file: Whether to log to file
        log_to_console: Whether to log to console
        log_file: Custom log file path (default: data/logs/pipeline.log)
        book_id: Book ID for per-book logging
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Clear existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Set log level
    level = getattr(logging, log_level.upper(), logging.INFO)
    logger.setLevel(level)
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    simple_formatter = logging.Formatter(
        '%(levelname)s: %(message)s'
    )
    
    # Console handler
    if log_to_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(simple_formatter)
        logger.addHandler(console_handler)
    
    # File handler
    if log_to_file:
        if log_file is None:
            # Default log file
            log_dir = Path("data/logs")
            log_dir.mkdir(parents=True, exist_ok=True)
            
            if book_id:
                log_file = log_dir / f"{book_id}.log"
            else:
                log_file = log_dir / "pipeline.log"
        else:
            log_file = Path(log_file)
            log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(level)
        file_handler.setFormatter(detailed_formatter)
        logger.addHandler(file_handler)
    
    return logger


def get_logger(name: str = "pipeline") -> logging.Logger:
    """
    Get an existing logger or create a basic one.
    
    Args:
        name: Logger name
        
    Returns:
        Logger instance
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        # Set up basic logger if none exists
        logger = setup_logger(name)
    return logger


class LogContext:
    """
    Context manager for adding context to log messages.
    
    Example:
        >>> with LogContext(logger, book_id="maps_of_meaning", stage="extract"):
        >>>     logger.info("Processing chunk")
        # Output: INFO: [maps_of_meaning:extract] Processing chunk
    """
    
    def __init__(self, logger: logging.Logger, **context):
        self.logger = logger
        self.context = context
        self.old_factory = None
    
    def __enter__(self):
        self.old_factory = logging.getLogRecordFactory()
        
        def record_factory(*args, **kwargs):
            record = self.old_factory(*args, **kwargs)
            # Add context to the message
            context_str = ":".join(str(v) for v in self.context.values())
            record.msg = f"[{context_str}] {record.msg}"
            return record
        
        logging.setLogRecordFactory(record_factory)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        logging.setLogRecordFactory(self.old_factory)


def log_stage_start(logger: logging.Logger, stage_name: str, book_id: Optional[str] = None):
    """
    Log the start of a pipeline stage.
    
    Args:
        logger: Logger instance
        stage_name: Name of the stage
        book_id: Optional book identifier
    """
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if book_id:
        logger.info(f"{'=' * 60}")
        logger.info(f"STAGE: {stage_name}")
        logger.info(f"BOOK: {book_id}")
        logger.info(f"TIME: {timestamp}")
        logger.info(f"{'=' * 60}")
    else:
        logger.info(f"{'=' * 60}")
        logger.info(f"STAGE: {stage_name}")
        logger.info(f"TIME: {timestamp}")
        logger.info(f"{'=' * 60}")


def log_stage_end(logger: logging.Logger, stage_name: str, success: bool = True, elapsed_seconds: Optional[float] = None):
    """
    Log the end of a pipeline stage.
    
    Args:
        logger: Logger instance
        stage_name: Name of the stage
        success: Whether stage completed successfully
        elapsed_seconds: Optional elapsed time
    """
    status = "COMPLETED" if success else "FAILED"
    logger.info(f"{'-' * 60}")
    if elapsed_seconds is not None:
        logger.info(f"{stage_name} {status} (took {elapsed_seconds:.1f}s)")
    else:
        logger.info(f"{stage_name} {status}")
    logger.info(f"{'-' * 60}\n")
