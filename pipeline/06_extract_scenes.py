#!/usr/bin/env python3
"""
STAGE 6: Extract Scene Plan

Goal:
    Convert the video script into a scene plan JSON with image prompts.

Inputs:
    - data/scripts/{book_id}.script.txt

Outputs:
    - data/scene_plans/{book_id}.scenes.json

Usage:
    python pipeline/06_extract_scenes.py --book <book_id>
    python pipeline/06_extract_scenes.py --all
"""

import argparse
import json
import sys
import time
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import requests

from src.utils import (
    ensure_dir,
    get_book_id,
    list_books,
    read_text,
    write_json,
    file_exists,
    get_data_dir,
    setup_logger,
    get_project_root
)


def load_settings():
    """Load pipeline settings"""
    import yaml
    root = get_project_root()
    settings_path = root / "config" / "settings.yaml"
    with open(settings_path, 'r') as f:
        return yaml.safe_load(f)


def load_prompt_template():
    """Load scene extraction prompt template"""
    root = get_project_root()
    prompt_path = root / "config" / "prompts" / "scene_extraction.txt"
    return read_text(str(prompt_path))


def check_ollama(logger):
    """Check if Ollama is accessible"""
    import os
    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    try:
        response = requests.get(f"{ollama_url}/api/tags", timeout=5)
        response.raise_for_status()
        logger.info(f"✓ Ollama is accessible at {ollama_url}")
        return ollama_url
    except Exception as e:
        logger.error(f"✗ Cannot reach Ollama at {ollama_url}")
        logger.error(f"   Error: {e}")
        logger.error("   Start Ollama with: ollama serve")
        sys.exit(1)


def call_ollama(prompt, logger):
    """Call Ollama API to extract scenes"""
    import os
    
    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "mistral")
    api_url = f"{ollama_url}/api/generate"
    
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.3,  # Lower temperature for more structured output
            "num_predict": 4000   # Enough for scene JSON
        }
    }
    
    timeout = 180  # 3 minutes for scene extraction
    
    try:
        response = requests.post(api_url, json=payload, timeout=timeout)
        response.raise_for_status()
        result = response.json()
        return result.get("response", "").strip()
    except requests.exceptions.Timeout:
        logger.error(f"✗ Ollama request timed out after {timeout}s")
        return None
    except Exception as e:
        logger.error(f"✗ Ollama API error: {e}")
        return None


def parse_json_response(response_text, logger):
    """Extract and parse JSON from LLM response"""
    # Try to find JSON array in the response
    import re
    
    # Look for JSON array pattern
    json_match = re.search(r'\[[\s\S]*\]', response_text)
    if not json_match:
        logger.error("✗ No JSON array found in response")
        return None
    
    json_str = json_match.group(0)
    
    try:
        scenes = json.loads(json_str)
        if not isinstance(scenes, list):
            logger.error("✗ JSON is not an array")
            return None
        return scenes
    except json.JSONDecodeError as e:
        logger.error(f"✗ Failed to parse JSON: {e}")
        logger.debug(f"   Response excerpt: {json_str[:200]}...")
        return None


def extract_scenes(book_id, force, logger):
    """Extract scene plan from script"""
    data_dir = get_data_dir()
    
    # Input
    script_path = data_dir / "scripts" / f"{book_id}.script.txt"
    style_guide_path = data_dir / "visual_guides" / f"{book_id}.style.json"
    
    # Output
    output_dir = data_dir / "scene_plans"
    ensure_dir(output_dir)
    output_path = output_dir / f"{book_id}.scenes.json"
    
    # Skip if exists
    if file_exists(output_path) and not force:
        logger.info(f"✓ Scene plan already exists: {output_path.name}")
        return True
    
    # Check input exists
    if not file_exists(script_path):
        logger.error(f"✗ Script not found: {script_path}")
        return False
    
    # Read script
    logger.info(f"Reading script from: {script_path.name}")
    script_text = read_text(str(script_path))
    
    if not script_text:
        logger.error("✗ Script is empty")
        return False
    
    word_count = len(script_text.split())
    logger.info(f"Script: {word_count} words")
    
    # Load settings
    settings = load_settings()
    scene_count = settings.get('scene_count', 10)
    logger.info(f"Target scenes: {scene_count}")
    
    # Load style guide if available
    style_guide_text = ""
    if file_exists(style_guide_path):
        logger.info("✓ Found style guide, will use for consistency")
        style_guide = json.loads(read_text(str(style_guide_path)))
        
        # Format style guide for prompt
        style_parts = []
        style_parts.append("\nVISUAL STYLE GUIDE:")
        style_parts.append(f"Art Style: {style_guide.get('style', 'N/A')}")
        style_parts.append(f"Color Palette: {style_guide.get('color_palette', 'N/A')}")
        style_parts.append(f"Mood: {style_guide.get('mood', 'N/A')}")
        
        if style_guide.get('characters'):
            style_parts.append("\nCharacters:")
            for name, desc in style_guide['characters'].items():
                style_parts.append(f"  - {name}: {desc}")
        
        if style_guide.get('settings'):
            style_parts.append("\nSettings:")
            for name, desc in style_guide['settings'].items():
                style_parts.append(f"  - {name}: {desc}")
        
        style_parts.append("\nUSE THESE DESCRIPTIONS in your image prompts to maintain visual consistency.\n")
        style_guide_text = "\n".join(style_parts)
    else:
        logger.warning("⚠ No style guide found, images may be inconsistent")
        logger.info("  Run 05.5_extract_style_guide.py first for better results")
    
    # Load prompt template
    prompt_template = load_prompt_template()
    prompt = prompt_template.replace("{scene_count}", str(scene_count))
    prompt = prompt.replace("{script}", style_guide_text + "\n\n" + script_text)
    
    # Call Ollama
    logger.info("Extracting scenes using Ollama...")
    response = call_ollama(prompt, logger)
    
    if not response:
        logger.error("✗ Failed to get response from Ollama")
        return False
    
    # Parse JSON
    scenes = parse_json_response(response, logger)
    
    if not scenes:
        logger.error("✗ Failed to parse scene JSON")
        # Save raw response for debugging
        debug_path = output_dir / f"{book_id}.scenes.debug.txt"
        write_text(str(debug_path), response)
        logger.info(f"   Raw response saved to: {debug_path.name}")
        return False
    
    # Validate scenes
    scene_count = len(scenes)
    logger.info(f"✓ Extracted {scene_count} scenes")
    
    # Save scene plan
    write_json(str(output_path), scenes)
    logger.info(f"✓ Saved scene plan to: {output_path.name}")
    
    # Show summary
    total_duration = sum(s.get("duration_seconds", 0) for s in scenes)
    logger.info(f"✓ Total duration: {total_duration}s ({total_duration/60:.1f} minutes)")
    
    return True


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Stage 6: Extract scene plan from video script"
    )
    parser.add_argument(
        "--book",
        type=str,
        help="Book ID to process"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all books"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force regeneration even if output exists"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    # Setup logger
    log_level = "DEBUG" if args.verbose else "INFO"
    logger = setup_logger(
        "06_extract_scenes",
        log_level=log_level
    )
    
    logger.info("=" * 60)
    logger.info("STAGE: Extract Scene Plan")
    logger.info(f"TIME: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)
    
    # Check Ollama
    check_ollama(logger)
    
    # Get book list
    if args.all:
        books = list_books()
        if not books:
            logger.error("No books found in data/books/")
            sys.exit(1)
        book_ids = [get_book_id(book) for book in books]
    elif args.book:
        book_ids = [args.book]
    else:
        parser.print_help()
        sys.exit(1)
    
    # Process each book
    success_count = 0
    start_time = time.time()
    
    for book_id in book_ids:
        logger.info("")
        logger.info("=" * 60)
        logger.info(f"Book: {book_id}")
        logger.info("=" * 60)
        
        if extract_scenes(book_id, args.force, logger):
            success_count += 1
    
    # Summary
    elapsed = time.time() - start_time
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    logger.info("-" * 60)
    logger.info(f"Extract Scene Plan COMPLETED (took {elapsed:.1f}s)")
    logger.info("-" * 60)
    
    sys.exit(0 if success_count == len(book_ids) else 1)


if __name__ == "__main__":
    main()
