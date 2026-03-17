#!/usr/bin/env python3
"""
Stage 5.5: Extract Visual Style Guide

Analyze the script and extract character descriptions, settings, color palette,
and art style for consistent image generation.

Usage:
    python pipeline/05.5_extract_style_guide.py --book <book_id>
    python pipeline/05.5_extract_style_guide.py --all
    python pipeline/05.5_extract_style_guide.py --book <book_id> --force
"""

import argparse
import sys
from pathlib import Path
import time
import os
import yaml
import json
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
        'stream': False,
        'options': {
            'temperature': 0.3  # Lower temperature for more structured output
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


def extract_style_guide(book_id: str, force: bool, logger) -> bool:
    """
    Extract visual style guide from script.
    
    Args:
        book_id: Book identifier
        force: Force re-generation even if output exists
        logger: Logger instance
        
    Returns:
        True if successful
    """
    # Input path
    script_path = get_data_dir('scripts') / f"{book_id}.script.txt"
    
    if not file_exists(script_path):
        logger.error(f"Script not found: {script_path}")
        logger.info("Run 05_generate_script.py first")
        return False
    
    # Output path
    output_dir = get_data_dir('visual_guides')
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{book_id}.style.json"
    
    # Skip if already exists
    if file_exists(output_path) and not force:
        logger.info(f"Style guide already exists: {output_path}")
        logger.info("Use --force to re-generate")
        return True
    
    try:
        # Read script
        logger.info(f"Reading script from: {script_path}")
        script = read_text(script_path)
        
        # Load style guide extraction prompt
        template = load_prompt_template('visual_style_guide')
        prompt = template.replace('{script}', script)
        
        # Call Ollama to extract style guide
        logger.info("Extracting visual style guide...")
        response = call_ollama(prompt, logger, timeout=120)
        
        if not response:
            logger.error("Empty response from Ollama")
            return False
        
        # Parse JSON response
        # Sometimes LLMs wrap JSON in markdown code blocks, so let's handle that
        response = response.strip()
        if response.startswith('```json'):
            response = response[7:]
        if response.startswith('```'):
            response = response[3:]
        if response.endswith('```'):
            response = response[:-3]
        response = response.strip()
        
        try:
            style_guide = json.loads(response)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.debug(f"Response was: {response}")
            return False
        
        # Validate required fields
        required_fields = ['characters', 'settings', 'style', 'color_palette', 'mood']
        for field in required_fields:
            if field not in style_guide:
                logger.warning(f"Missing field in style guide: {field}")
                style_guide[field] = {} if field in ['characters', 'settings'] else 'not specified'
        
        # Write style guide
        with open(output_path, 'w') as f:
            json.dump(style_guide, f, indent=2)
        
        # Log stats
        char_count = len(style_guide.get('characters', {}))
        setting_count = len(style_guide.get('settings', {}))
        
        logger.info(f"✓ Style guide extracted:")
        logger.info(f"  - Characters: {char_count}")
        logger.info(f"  - Settings: {setting_count}")
        logger.info(f"  - Style: {style_guide.get('style', 'N/A')[:60]}...")
        logger.info(f"  - Color palette: {style_guide.get('color_palette', 'N/A')[:60]}...")
        logger.info(f"✓ Saved to: {output_path}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to extract style guide: {e}", exc_info=True)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Stage 5.5: Extract visual style guide from script"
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
    
    args = parser.parse_args()
    
    # Setup logger
    logger = setup_logger('extract_style_guide')
    
    # Log stage start
    log_stage_start(logger, "Extract Visual Style Guide")
    start_time = time.time()
    
    try:
        # Determine which books to process
        if args.all:
            # Find all script files
            scripts_dir = get_data_dir('scripts')
            script_files = list(scripts_dir.glob('*.script.txt'))
            if not script_files:
                logger.error("No scripts found")
                logger.info("Run 05_generate_script.py first")
                sys.exit(1)
            books = [f.stem.replace('.script', '') for f in script_files]
        elif args.book:
            # Verify book has a script
            script_path = get_data_dir('scripts') / f"{args.book}.script.txt"
            if not file_exists(script_path):
                logger.error(f"Script not found for book: {args.book}")
                logger.info("Run 05_generate_script.py first")
                sys.exit(1)
            books = [args.book]
        else:
            parser.print_help()
            sys.exit(1)
        
        # Process each book
        success_count = 0
        for book_id in books:
            logger.info("=" * 60)
            logger.info(f"Book: {book_id}")
            logger.info("=" * 60)
            
            if extract_style_guide(book_id, args.force, logger):
                success_count += 1
            
            logger.info("")
        
        # Summary
        logger.info("=" * 60)
        logger.info(f"Processed: {success_count}/{len(books)} books")
        logger.info("-" * 60)
        
        # Log stage end
        elapsed = time.time() - start_time
        log_stage_end(logger, "Extract Visual Style Guide", elapsed)
        
        sys.exit(0 if success_count == len(books) else 1)
        
    except KeyboardInterrupt:
        logger.warning("Interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
