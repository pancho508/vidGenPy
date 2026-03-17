"""
Process utilities for safely running subprocess commands.

Provides:
- Safe subprocess execution
- Stdout/stderr capture
- Timeout support
- Helpful error messages
"""

import subprocess
import logging
from typing import Tuple, Optional, List
from pathlib import Path


logger = logging.getLogger("pipeline.process")


class ProcessError(Exception):
    """Raised when a subprocess command fails."""
    pass


def run_command(
    command: List[str],
    timeout: Optional[int] = None,
    check: bool = True,
    capture_output: bool = True,
    cwd: Optional[str | Path] = None,
    env: Optional[dict] = None
) -> Tuple[int, str, str]:
    """
    Run a shell command safely and capture output.
    
    Args:
        command: Command and arguments as list
        timeout: Timeout in seconds (None for no timeout)
        check: Raise exception on non-zero exit code
        capture_output: Capture stdout/stderr
        cwd: Working directory
        env: Environment variables
        
    Returns:
        Tuple of (return_code, stdout, stderr)
        
    Raises:
        ProcessError: If command fails and check=True
        subprocess.TimeoutExpired: If timeout is exceeded
    """
    logger.debug(f"Running command: {' '.join(command)}")
    
    try:
        result = subprocess.run(
            command,
            timeout=timeout,
            capture_output=capture_output,
            text=True,
            cwd=cwd,
            env=env
        )
        
        if check and result.returncode != 0:
            error_msg = f"Command failed with exit code {result.returncode}: {' '.join(command)}"
            if result.stderr:
                error_msg += f"\nStderr: {result.stderr}"
            logger.error(error_msg)
            raise ProcessError(error_msg)
        
        return result.returncode, result.stdout, result.stderr
        
    except subprocess.TimeoutExpired as e:
        logger.error(f"Command timed out after {timeout}s: {' '.join(command)}")
        raise
    except FileNotFoundError as e:
        error_msg = f"Command not found: {command[0]}"
        logger.error(error_msg)
        raise ProcessError(error_msg) from e


def run_ffmpeg(
    args: List[str],
    timeout: Optional[int] = None
) -> Tuple[int, str, str]:
    """
    Run an ffmpeg command.
    
    Args:
        args: FFmpeg arguments (without 'ffmpeg' prefix)
        timeout: Timeout in seconds
        
    Returns:
        Tuple of (return_code, stdout, stderr)
    """
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    ffmpeg_path = os.getenv('FFMPEG_PATH', 'ffmpeg')
    
    command = [ffmpeg_path] + args
    return run_command(command, timeout=timeout)


def run_whisper(
    audio_file: str | Path,
    model_path: str | Path,
    output_format: str = "srt",
    timeout: Optional[int] = 300
) -> Tuple[int, str, str]:
    """
    Run whisper-cli for transcription.
    
    Args:
        audio_file: Path to audio file
        model_path: Path to whisper model
        output_format: Output format (srt, txt, vtt)
        timeout: Timeout in seconds
        
    Returns:
        Tuple of (return_code, stdout, stderr)
    """
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    whisper_path = os.getenv('WHISPER_PATH', 'whisper-cli')
    
    command = [
        whisper_path,
        '-m', str(model_path),
        '-f', str(audio_file),
        f'-o{output_format}'
    ]
    
    return run_command(command, timeout=timeout)


def run_say(
    text: str,
    output_file: str | Path,
    voice: str = "Daniel",
    timeout: Optional[int] = 300
) -> Tuple[int, str, str]:
    """
    Run macOS 'say' command for text-to-speech.
    
    Args:
        text: Text to speak
        output_file: Output audio file path
        voice: Voice name
        timeout: Timeout in seconds
        
    Returns:
        Tuple of (return_code, stdout, stderr)
    """
    command = [
        'say',
        '-v', voice,
        '-o', str(output_file),
        '--file-format=AIFF',
        text
    ]
    
    return run_command(command, timeout=timeout)


def check_command_exists(command: str) -> bool:
    """
    Check if a command exists in the system PATH.
    
    Args:
        command: Command name to check
        
    Returns:
        True if command exists
    """
    try:
        result = subprocess.run(
            ['which', command],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except Exception:
        return False


def get_command_version(command: str, version_flag: str = '--version') -> Optional[str]:
    """
    Get the version of a command.
    
    Args:
        command: Command name
        version_flag: Flag to get version (default: --version)
        
    Returns:
        Version string or None if failed
    """
    try:
        result = subprocess.run(
            [command, version_flag],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            return result.stdout.strip().split('\n')[0]
    except Exception:
        pass
    return None
