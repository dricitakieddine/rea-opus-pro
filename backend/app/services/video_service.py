"""Video metadata extraction using FFprobe."""

import json
import os
import subprocess
from typing import Optional

from ..config import settings


def extract_metadata(
    video_path: str,
    ffprobe_path: str = "ffprobe",
) -> dict:
    """Extract video metadata using FFprobe.

    Returns a dict with:
        duration: float (seconds)
        fps: float
        width: int
        height: int
        size_bytes: int
    """
    if not os.path.exists(video_path):  # type: ignore[name-defined]
        raise FileNotFoundError(f"Video file not found: {video_path}")

    file_size = os.path.getsize(video_path)  # type: ignore[name-defined]

    cmd = [
        ffprobe_path,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        video_path,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(
            f"FFprobe failed: {result.stderr.strip() or 'unknown error'}"
        )

    data = json.loads(result.stdout)

    # Find the video stream
    video_stream = None
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            video_stream = stream
            break

    if video_stream is None:
        raise ValueError("No video stream found in file")

    # Parse duration
    duration = float(data.get("format", {}).get("duration", 0) or 0)

    # Parse FPS
    fps = 0.0
    avg_frame_rate = video_stream.get("avg_frame_rate", "0/1")
    if avg_frame_rate and avg_frame_rate != "0/1":
        try:
            num, den = avg_frame_rate.split("/")
            fps = float(num) / float(den) if float(den) != 0 else 0.0
        except (ValueError, ZeroDivisionError):
            fps = 0.0

    # Parse dimensions
    width = int(video_stream.get("width", 0) or 0)
    height = int(video_stream.get("height", 0) or 0)

    return {
        "duration": round(duration, 2),
        "fps": round(fps, 4),
        "width": width,
        "height": height,
        "size_bytes": file_size,
    }


def get_duration(video_path: str, ffprobe_path: str = "ffprobe") -> float:
    """Return video duration in seconds."""
    metadata = extract_metadata(video_path, ffprobe_path)
    return metadata["duration"]