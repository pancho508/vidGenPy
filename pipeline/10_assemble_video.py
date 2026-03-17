#!/usr/bin/env python3
"""
STAGE 10: Assemble Video

Goal:
    Combine images, narration, and subtitles into final MP4.

Inputs:
    - data/scene_plans/{book_id}.scenes.json
    - data/images/{book_id}/scene_*.png
    - data/audio/{book_id}.wav
    - data/subtitles/{book_id}.srt

Outputs:
    - data/videos/{book_id}.mp4

Usage:
    python pipeline/10_assemble_video.py --book <book_id>
    python pipeline/10_assemble_video.py --all
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import (
    ensure_dir,
    get_book_id,
    list_books,
    read_json,
    file_exists,
    get_data_dir,
    setup_logger,
    run_command
)


def get_audio_duration(audio_path, logger):
    """Get audio duration in seconds using ffprobe"""
    ffprobe_cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio_path)
    ]
    
    returncode, duration_str, _ = run_command(ffprobe_cmd, timeout=10, check=False)
    
    if returncode == 0 and duration_str:
        try:
            return float(duration_str.strip())
        except ValueError:
            logger.warning("Could not parse audio duration")
            return None
    return None


def create_video_filter(scenes, images_dir, total_duration, subtitle_path=None, width=1280, height=720):
    """
    Create ffmpeg filter_complex for slideshow with Ken Burns effects.
    
    This creates a zoompan effect for each image to add motion.
    """
    filters = []
    
    # Calculate actual duration per scene based on scene plan
    scene_durations = [s.get("duration_seconds", 10) for s in scenes]
    total_planned = sum(scene_durations)
    
    # Scale durations to match actual audio length
    if total_planned > 0:
        scale_factor = total_duration / total_planned
        scene_durations = [d * scale_factor for d in scene_durations]
    
    # Build filter for each scene
    for i, scene in enumerate(scenes):
        scene_num = scene.get("scene_number", i + 1)
        duration = scene_durations[i]
        fps = 30
        frames = int(duration * fps)
        
        image_path = images_dir / f"scene_{scene_num:02d}.png"
        
        # Ken Burns effect: slow zoom in
        # zoompan filter: zoom from 1.0 to 1.1 over the duration
        # x and y keep the image centered
        # setpts=PTS-STARTPTS ensures proper timestamp handling
        zoom_filter = (
            f"[{i}:v]scale={width*2}:{height*2},"
            f"zoompan=z='min(zoom+0.0015,1.1)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={width}x{height}:fps={fps},"
            f"trim=duration={duration},setpts=PTS-STARTPTS[v{i}]"
        )
        filters.append(zoom_filter)
    
    # Concatenate all video segments
    concat_inputs = "".join(f"[v{i}]" for i in range(len(scenes)))
    
    if subtitle_path:
        # Output to intermediate label for subtitle burning
        concat_filter = f"{concat_inputs}concat=n={len(scenes)}:v=1:a=0[vid]"
        filters.append(concat_filter)
        
        # Add subtitles
        # For subtitles filter, we need to use filename= parameter
        # and escape path properly
        path_str = str(subtitle_path).replace('\\', '/').replace(':', '\\:')
        subtitle_filter = f"[vid]subtitles=filename='{path_str}'[vout]"
        filters.append(subtitle_filter)
    else:
        # Output directly to final label
        concat_filter = f"{concat_inputs}concat=n={len(scenes)}:v=1:a=0[vout]"
        filters.append(concat_filter)
    
    return ";".join(filters)


def assemble_video(book_id, force, logger):
    """Assemble final video from all components"""
    data_dir = get_data_dir()
    
    # Inputs
    scene_plan_path = data_dir / "scene_plans" / f"{book_id}.scenes.json"
    images_dir = data_dir / "images" / book_id
    audio_path = data_dir / "audio" / f"{book_id}.wav"
    subtitle_path = data_dir / "subtitles" / f"{book_id}.srt"
    
    # Output
    output_dir = data_dir / "videos"
    ensure_dir(output_dir)
    video_path = output_dir / f"{book_id}.mp4"
    
    # Skip if exists
    if file_exists(video_path) and not force:
        logger.info(f"✓ Video already exists: {video_path.name}")
        return True
    
    # Check inputs
    missing = []
    if not file_exists(scene_plan_path):
        missing.append(f"Scene plan: {scene_plan_path}")
    if not file_exists(audio_path):
        missing.append(f"Audio: {audio_path}")
    if not images_dir.exists():
        missing.append(f"Images directory: {images_dir}")
    
    if missing:
        logger.error("✗ Missing required inputs:")
        for item in missing:
            logger.error(f"   - {item}")
        return False
    
    # Load scene plan
    logger.info(f"Reading scene plan: {scene_plan_path.name}")
    scenes = read_json(str(scene_plan_path))
    
    if not scenes or not isinstance(scenes, list):
        logger.error("✗ Invalid scene plan")
        return False
    
    scene_count = len(scenes)
    logger.info(f"Scenes: {scene_count}")
    
    # Verify all images exist
    missing_images = []
    for scene in scenes:
        scene_num = scene.get("scene_number", 0)
        image_path = images_dir / f"scene_{scene_num:02d}.png"
        if not image_path.exists():
            missing_images.append(f"scene_{scene_num:02d}.png")
    
    if missing_images:
        logger.error(f"✗ Missing {len(missing_images)} images:")
        for img in missing_images[:5]:
            logger.error(f"   - {img}")
        return False
    
    # Get audio duration
    logger.info("Analyzing audio duration...")
    audio_duration = get_audio_duration(audio_path, logger)
    
    if not audio_duration:
        logger.error("✗ Could not determine audio duration")
        return False
    
    logger.info(f"Audio duration: {int(audio_duration // 60)}m {int(audio_duration % 60)}s")
    
    # Check for subtitles (optional)
    has_subtitles = file_exists(subtitle_path)
    if has_subtitles:
        logger.info(f"Subtitles available: {subtitle_path.name}")
        logger.info("Adding subtitles as soft subs (embedded track)")
    else:
        logger.warning("⚠ No subtitles found, video will have no captions")
    
    # Build ffmpeg command
    logger.info("Assembling video...")
    
    ffmpeg_path = os.getenv("FFMPEG_PATH", "ffmpeg")
    
    # Create input list for images
    input_args = []
    for scene in scenes:
        scene_num = scene.get("scene_number", 0)
        image_path = images_dir / f"scene_{scene_num:02d}.png"
        input_args.extend(["-loop", "1", "-i", str(image_path)])
    
    # Add audio input
    input_args.extend(["-i", str(audio_path)])
    
    # Create filter_complex for Ken Burns effect
    # Add subtitle input if available
    if has_subtitles:
        input_args.extend(["-i", str(subtitle_path)])
    
    # Create filter_complex for Ken Burns effect
    video_filter = create_video_filter(
        scenes, 
        images_dir, 
        audio_duration,
        subtitle_path=None  # Don't burn subs in filter
    )
    
    # Build final command
    ffmpeg_cmd = [
        ffmpeg_path,
        "-y",  # Overwrite output
    ]
    
    ffmpeg_cmd.extend(input_args)
    
    ffmpeg_cmd.extend([
        "-filter_complex", video_filter,
        "-map", "[vout]",
        "-map", f"{len(scenes)}:a",  # Audio from last input
    ])
    
    # Add subtitle mapping if available
    if has_subtitles:
        ffmpeg_cmd.extend([
            "-map", f"{len(scenes)+1}:s",  # Subtitle from input after audio
            "-c:s", "mov_text",  # Use mov_text codec for MP4 compatibility
            "-metadata:s:s:0", "language=eng"
        ])
    
    # Output settings
    ffmpeg_cmd.extend([
        "-c:v", "libx264",           # H.264 video codec
        "-preset", "medium",          # Encoding speed/quality tradeoff
        "-crf", "23",                 # Quality (lower = better, 23 is default)
        "-pix_fmt", "yuv420p",        # Pixel format for compatibility
        "-c:a", "aac",                # AAC audio codec
        "-b:a", "192k",               # Audio bitrate
        "-shortest",                  # End when shortest input ends (audio)
        str(video_path)
    ])
    
    # Run ffmpeg (this may take a while)
    logger.info("Encoding video (this may take several minutes)...")
    
    returncode, stdout, stderr = run_command(ffmpeg_cmd, timeout=600, check=False)
    
    if returncode != 0:
        logger.error("✗ Failed to assemble video")
        if stderr:
            # Show last few lines of error
            error_lines = stderr.strip().split('\n')
            for line in error_lines[-10:]:
                logger.error(f"   {line}")
        return False
    
    # Check output was created
    if not file_exists(video_path):
        logger.error("✗ Video file was not created")
        return False
    
    # Get video info
    video_size = video_path.stat().st_size
    logger.info(f"✓ Video created: {video_size / 1024 / 1024:.1f} MB")
    
    # Get video duration
    video_duration = get_audio_duration(video_path, logger)
    if video_duration:
        logger.info(f"✓ Duration: {int(video_duration // 60)}m {int(video_duration % 60)}s")
    
    logger.info(f"✓ Saved to: {video_path}")
    
    return True


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Stage 10: Assemble final video"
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
        "10_assemble_video",
        log_level=log_level
    )
    
    logger.info("=" * 60)
    logger.info("STAGE: Assemble Video")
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
        
        if assemble_video(book_id, args.force, logger):
            success_count += 1
    
    # Summary
    elapsed = time.time() - start_time
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Processed: {success_count}/{len(book_ids)} books")
    logger.info("-" * 60)
    logger.info(f"Assemble Video COMPLETED (took {elapsed:.1f}s)")
    logger.info("-" * 60)
    
    sys.exit(0 if success_count == len(book_ids) else 1)


if __name__ == "__main__":
    main()
