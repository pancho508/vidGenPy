#!/usr/bin/env python3
"""
STAGE 7: Generate Images

Goal:
    Generate images for each scene using ComfyUI/SDXL.

Inputs:
    - data/scene_plans/{book_id}.scenes.json

Outputs:
    - data/images/{book_id}/scene_01.png
    - data/images/{book_id}/scene_02.png
    - etc.

Usage:
    python pipeline/07_generate_images.py --book <book_id>
    python pipeline/07_generate_images.py --all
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
    read_json,
    read_text,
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


def refine_prompt_with_style(original_prompt, style_guide, logger):
    """
    Enhance image prompt with style guide information for consistency.
    
    Args:
        original_prompt: The base image prompt from scene extraction
        style_guide: Dict with characters, settings, style, color_palette
        logger: Logger instance
        
    Returns:
        Enhanced prompt string
    """
    if not style_guide:
        return original_prompt
    
    # Build style additions
    style_additions = []
    
    # Add overall art style
    if style_guide.get('style'):
        style_additions.append(style_guide['style'])
    
    # Add color palette guidance
    if style_guide.get('color_palette'):
        style_additions.append(style_guide['color_palette'])
    
    # Combine original prompt with style
    if style_additions:
        enhanced = f"{original_prompt}, {', '.join(style_additions)}"
    else:
        enhanced = original_prompt
    
    logger.debug(f"  Original: {original_prompt[:80]}...")
    logger.debug(f"  Enhanced: {enhanced[:80]}...")
    
    return enhanced


def check_comfyui(logger):
    """Check if ComfyUI is accessible"""
    import os
    comfyui_url = os.getenv("COMFYUI_URL", "http://localhost:8188")
    
    try:
        response = requests.get(f"{comfyui_url}/system_stats", timeout=5)
        response.raise_for_status()
        logger.info(f"✓ ComfyUI is accessible at {comfyui_url}")
        return comfyui_url
    except Exception as e:
        logger.error(f"✗ Cannot reach ComfyUI at {comfyui_url}")
        logger.error(f"   Error: {e}")
        logger.error("   Start ComfyUI with: cd ComfyUI && python main.py")
        sys.exit(1)


def create_workflow(prompt, seed, output_filename, settings):
    """Create a simple ComfyUI workflow for SDXL image generation"""
    
    width = settings.get("image_width", 1024)
    height = settings.get("image_height", 1024)
    steps = settings.get("image_steps", 25)
    
    # This is a minimal SDXL workflow
    # Assumes SDXL checkpoint is available in ComfyUI
    workflow = {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "cfg": 7.0,
                "denoise": 1.0,
                "latent_image": ["5", 0],
                "model": ["4", 0],
                "negative": ["7", 0],
                "positive": ["6", 0],
                "sampler_name": "dpmpp_2m",
                "scheduler": "karras",
                "seed": seed,
                "steps": steps
            }
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {
                "ckpt_name": "sd_xl_base_1.0.safetensors"
            }
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {
                "batch_size": 1,
                "height": height,
                "width": width
            }
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "clip": ["4", 1],
                "text": prompt
            }
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "clip": ["4", 1],
                "text": "text, watermark, signature, blurry, ugly, distorted"
            }
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": ["3", 0],
                "vae": ["4", 2]
            }
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {
                "filename_prefix": output_filename,
                "images": ["8", 0]
            }
        }
    }
    
    return workflow


def queue_workflow(comfyui_url, workflow, logger):
    """Queue a workflow for generation"""
    try:
        payload = {"prompt": workflow}
        response = requests.post(
            f"{comfyui_url}/prompt",
            json=payload,
            timeout=10
        )
        response.raise_for_status()
        result = response.json()
        prompt_id = result.get("prompt_id")
        return prompt_id
    except Exception as e:
        logger.error(f"✗ Failed to queue workflow: {e}")
        return None


def wait_for_completion(comfyui_url, prompt_id, logger, timeout=300):
    """Wait for workflow to complete"""
    import time
    
    start = time.time()
    while time.time() - start < timeout:
        try:
            response = requests.get(f"{comfyui_url}/history/{prompt_id}", timeout=5)
            response.raise_for_status()
            history = response.json()
            
            if prompt_id in history:
                status = history[prompt_id].get("status", {})
                if status.get("completed", False):
                    return True
                if "error" in status:
                    logger.error(f"✗ ComfyUI error: {status['error']}")
                    return False
            
            time.sleep(2)
        except Exception as e:
            logger.debug(f"Polling error: {e}")
            time.sleep(2)
    
    logger.error(f"✗ Timeout waiting for image generation")
    return False


def generate_image(scene, book_id, comfyui_url, settings, style_guide, logger):
    """Generate a single image for a scene"""
    scene_num = scene.get("scene_number", 0)
    prompt = scene.get("image_prompt", "")
    
    if not prompt:
        logger.warning(f"⚠ Scene {scene_num} has no image prompt, skipping")
        return False
    
    # Refine prompt with style guide for consistency
    prompt = refine_prompt_with_style(prompt, style_guide, logger)
    
    # Output path
    data_dir = get_data_dir()
    output_dir = data_dir / "images" / book_id
    ensure_dir(output_dir)
    
    output_filename = f"scene_{scene_num:02d}"
    output_path = output_dir / f"{output_filename}.png"
    
    # Skip if exists
    if file_exists(output_path):
        logger.info(f"✓ Scene {scene_num}: already exists")
        return True
    
    logger.info(f"Generating: scene_{scene_num:02d}")
    logger.debug(f"  Prompt: {prompt[:100]}...")
    
    # Create workflow
    seed = scene_num * 1000  # Deterministic but varied seeds
    workflow = create_workflow(prompt, seed, output_filename, settings)
    
    # Queue workflow
    prompt_id = queue_workflow(comfyui_url, workflow, logger)
    if not prompt_id:
        return False
    
    # Wait for completion
    if not wait_for_completion(comfyui_url, prompt_id, logger):
        return False
    
    # ComfyUI saves to its output directory
    # We need to move it to our data/images folder
    # For now, assume ComfyUI output is in ComfyUI/output/
    # This will need to be adjusted based on actual ComfyUI setup
    
    # Check if file was created
    # Note: ComfyUI adds a counter suffix like _00001
    comfy_pattern = f"{output_filename}_*.png"
    
    # Try to find the generated file in ComfyUI output
    root = get_project_root()
    comfy_output = root / "ComfyUI" / "output"
    
    if comfy_output.exists():
        matches = list(comfy_output.glob(comfy_pattern))
        if matches:
            # Use the most recent one
            latest = max(matches, key=lambda p: p.stat().st_mtime)
            
            # Copy to our output location
            import shutil
            shutil.copy(latest, output_path)
            logger.info(f"✓ Saved: {output_path.name}")
            
            # Optionally clean up ComfyUI output
            # latest.unlink()
            
            return True
    
    logger.warning(f"⚠ Image generated but not found in expected location")
    logger.info(f"   Check ComfyUI/output/ for: {comfy_pattern}")
    return False


def generate_images(book_id, force, logger):
    """Generate all images for a book"""
    data_dir = get_data_dir()
    settings = load_settings()
    
    # Input
    scene_plan_path = data_dir / "scene_plans" / f"{book_id}.scenes.json"
    style_guide_path = data_dir / "visual_guides" / f"{book_id}.style.json"
    
    # Check input
    if not file_exists(scene_plan_path):
        logger.error(f"✗ Scene plan not found: {scene_plan_path}")
        logger.error("   Run: python pipeline/06_extract_scenes.py first")
        return False
    
    # Load scene plan
    logger.info(f"Reading scene plan: {scene_plan_path.name}")
    scenes = read_json(str(scene_plan_path))
    
    if not scenes or not isinstance(scenes, list):
        logger.error("✗ Invalid scene plan format")
        return False
    
    scene_count = len(scenes)
    logger.info(f"Found {scene_count} scenes to generate")
    
    # Load style guide if available
    style_guide = None
    if file_exists(style_guide_path):
        logger.info("✓ Loading style guide for consistent visuals")
        style_guide = json.loads(read_text(str(style_guide_path)))
        logger.info(f"  Style: {style_guide.get('style', 'N/A')[:60]}...")
    else:
        logger.warning("⚠ No style guide found, images may vary in style")
        logger.info("  Run: python pipeline/05.5_extract_style_guide.py first")
    
    # Check ComfyUI
    comfyui_url = check_comfyui(logger)
    
    # Generate each image
    success_count = 0
    for scene in scenes:
        if generate_image(scene, book_id, comfyui_url, settings, style_guide, logger):
            success_count += 1
    
    logger.info("")
    logger.info(f"✓ Generated: {success_count}/{scene_count} images")
    
    return success_count == scene_count


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Stage 7: Generate images for scenes"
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
        "07_generate_images",
        log_level=log_level
    )
    
    logger.info("=" * 60)
    logger.info("STAGE: Generate Images")
    logger.info(f"TIME: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)
    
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
        
        if generate_images(book_id, args.force, logger):
            success_count += 1
    
    # Summary
    elapsed = time.time() - start_time
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    logger.info("-" * 60)
    logger.info(f"Generate Images COMPLETED (took {elapsed:.1f}s)")
    logger.info("-" * 60)
    
    sys.exit(0 if success_count == len(book_ids) else 1)


if __name__ == "__main__":
    main()
