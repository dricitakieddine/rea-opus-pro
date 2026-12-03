"""Clip rendering using FFmpeg.

Renders a clip from the source video with optional:
  - Aspect ratio conversion (9:16, 1:1, 16:9)
  - Smart vertical reframing (face-aware cropping)
  - Burned-in captions (SRT/ASS via FFmpeg libass)

All processing is done with FFmpeg filters applied in the correct order:
  1. Crop (reframe)
  2. Scale
  3. Burn captions (subtitles filter)

Output is always 1080x1920 (9:16) H.264/AAC with yuv420p pixel format
and faststart enabled, optimized for mobile short-form platforms.
"""

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple

import cv2

from ..config import settings
from .caption_service import generate_ass, save_ass

logger = logging.getLogger(__name__)

# ═════════════════════════════════════════════════════════════════════════════
# Quality presets based on source resolution
# ═════════════════════════════════════════════════════════════════════════════

# For 720p+ sources: higher quality, slower encode to preserve detail
HIGH_QUALITY_PRESET = {
    "crf": 20,
    "preset": "slow",
}

# For sources below 720p: don't pretend they're high quality; use
# reasonable settings and clearly mark them as low-resolution input.
LOW_QUALITY_PRESET = {
    "crf": 23,
    "preset": "medium",
}

# Minimum source height to be considered "high resolution" for encode
# purposes. Below this, we still output 1080x1920 but don't upscale
# unnecessarily and we use lighter encode settings.
HIGH_RES_THRESHOLD = 720


def _quality_preset_for_source(video_w: int, video_h: int) -> dict:
    """Pick encode settings based on source resolution.

    720p+ sources get higher-quality settings. Lower-resolution sources
    get lighter settings -- we never pretend low-res footage is HD.
    """
    if video_w >= HIGH_RES_THRESHOLD or video_h >= HIGH_RES_THRESHOLD:
        return HIGH_QUALITY_PRESET
    return LOW_QUALITY_PRESET


# ═════════════════════════════════════════════════════════════════════════════
# Face detection
# ═════════════════════════════════════════════════════════════════════════════

def _detect_face_positions(
    source_path: str,
    start_time: float,
    end_time: float,
    ffmpeg_path: str = "ffmpeg",
    max_samples: int = 5,
) -> list:
    """Sample frames from the video clip range and detect face positions.

    Uses OpenCV face detection. On OpenCV 4.x this uses Haar cascades
    (CascadeClassifier); on OpenCV 5.x where Haar cascades were removed,
    it gracefully degrades to an empty list (center crop fallback).

    Returns a list of (center_x, center_y, width, height) tuples in
    original video coordinates, or an empty list if no faces are found
    or face detection is unavailable.
    """
    duration = end_time - start_time
    if duration <= 0:
        return []

    face_cascade = None
    try:
        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        if face_cascade.empty():
            face_cascade = None
    except AttributeError:
        # OpenCV 5.x removed CascadeClassifier entirely.
        logger.warning(
            "OpenCV %s does not support CascadeClassifier (Haar cascades "
            "were removed). Falling back to center-crop reframing.",
            cv2.__version__,
        )
        return []

    if face_cascade is None:
        logger.warning(
            "Haar cascade face detection model not available. "
            "Falling back to center-crop reframing."
        )
        return []

    sample_fps = min(max_samples / max(duration, 1), 1.0)

    temp_dir = tempfile.gettempdir()
    frame_pattern = os.path.join(temp_dir, f"face_frames_{os.getpid()}_%03d.jpg")

    try:
        cmd = [
            ffmpeg_path, "-y",
            "-ss", str(start_time),
            "-t", str(duration),
            "-i", source_path,
            "-vf", f"fps={sample_fps}",
            "-q:v", "2",
            frame_pattern,
        ]
        subprocess.run(cmd, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return []

    import glob

    face_positions = []
    frame_files = sorted(glob.glob(frame_pattern))

    for frame_path in frame_files:
        try:
            img = cv2.imread(frame_path)
            if img is None:
                continue

            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            h, w = gray.shape
            min_size = max(20, min(w, h) // 20)
            faces = face_cascade.detectMultiScale(
                gray, 1.1, 4, minSize=(min_size, min_size)
            )

            for (x, y, fw, fh) in faces:
                face_positions.append((x + fw // 2, y + fh // 2, fw, fh))

            os.remove(frame_path)
        except Exception:
            pass

    for f in glob.glob(frame_pattern):
        try:
            os.remove(f)
        except Exception:
            pass

    return face_positions


def _calculate_face_aware_crop(
    face_positions: list,
    video_w: int,
    video_h: int,
    crop_w: int,
    crop_h: int,
) -> tuple:
    """Calculate optimal crop window based on detected face positions.

    Weights faces by size (larger faces are likely closer/more important).
    Returns (x, y) origin for the FFmpeg crop filter, clamped to video bounds.
    """
    if not face_positions:
        # No faces detected: center crop
        x = max(0, (video_w - crop_w) // 2)
        y = max(0, (video_h - crop_h) // 2)
        return (x, y)

    # Weight faces by area (larger faces = more important)
    total_weight = sum(w * h for _, _, w, h in face_positions)
    if total_weight == 0:
        total_weight = 1

    # Weighted average of face centers
    avg_x = sum(cx * w * h for cx, _, w, h in face_positions) / total_weight
    avg_y = sum(cy * w * h for _, cy, w, h in face_positions) / total_weight

    # Center the crop window on the weighted average face position
    x = int(avg_x - crop_w / 2)
    y = int(avg_y - crop_h / 2)

    # Clamp to video bounds
    x = max(0, min(x, video_w - crop_w))
    y = max(0, min(y, video_h - crop_h))

    return (x, y)


def _get_video_dimensions(source_path: str, ffprobe_path: str = "ffprobe") -> Tuple[int, int]:
    """Get video width and height using ffprobe."""
    import json

    cmd = [
        ffprobe_path,
        "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        "-select_streams", "v:0",
        source_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        return (0, 0)

    data = json.loads(result.stdout)
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video":
            w = int(stream.get("width", 0) or 0)
            h = int(stream.get("height", 0) or 0)
            return (w, h)
    return (0, 0)


def render_clip(
    source_path: str,
    start_time: float,
    end_time: float,
    output_dir: str,
    aspect_ratio: str = "9:16",
    reframe_enabled: bool = True,
    burn_captions: bool = True,
    ffmpeg_path: str = "ffmpeg",
    srt_path: Optional[str] = None,
    source_width: Optional[int] = None,
    source_height: Optional[int] = None,
) -> str:
    """Render a clip from the source video.

    Args:
        source_path: Path to the source video file.
        start_time: Start time in seconds.
        end_time: End time in seconds.
        output_dir: Directory for the output file.
        aspect_ratio: Target aspect ratio ("9:16", "1:1", "16:9").
        reframe_enabled: Whether to use smart reframing.
        burn_captions: Whether to burn captions into the video.
        ffmpeg_path: Path to FFmpeg executable.
        srt_path: Optional path to SRT/ASS file for burned-in captions.
        source_width: Optional source video width (detected if not given).
        source_height: Optional source video height (detected if not given).

    Returns:
        Path to the rendered MP4 file.
    """
    if not os.path.exists(source_path):
        raise FileNotFoundError(f"Source video not found: {source_path}")

    duration = end_time - start_time
    if duration <= 0:
        raise ValueError(f"Invalid duration: {duration}")

    os.makedirs(output_dir, exist_ok=True)

    # Generate output filename
    source_name = Path(source_path).stem
    safe_ratio = aspect_ratio.replace(":", "_")
    output_name = f"{source_name}_{start_time:.1f}_{end_time:.1f}_{safe_ratio}.mp4"
    output_path = os.path.join(output_dir, output_name)

    # Detect source dimensions if not provided
    if source_width is None or source_height is None:
        sw, sh = _get_video_dimensions(source_path, settings.ffmpeg_path)
        source_width = source_width or sw
        source_height = source_height or sh

    # Determine target resolution based on aspect ratio
    if aspect_ratio == "9:16":
        target_w, target_h = 1080, 1920
    elif aspect_ratio == "1:1":
        target_w, target_h = 1080, 1080
    else:  # 16:9
        target_w, target_h = 1920, 1080

    # Pick encode quality based on source resolution
    quality = _quality_preset_for_source(source_width or 0, source_height or 0)

    # Build FFmpeg filter chain
    vf_filters = []

    if reframe_enabled and aspect_ratio == "9:16":
        # Smart reframe: face-aware crop to 9:16, then scale
        video_w = source_width or 0
        video_h = source_height or 0
        if video_w > 0 and video_h > 0:
            crop_w = int(video_h * 9 / 16)
            crop_h = video_h

            # Detect faces and calculate optimal crop position
            face_positions = _detect_face_positions(
                source_path, start_time, end_time, settings.ffmpeg_path
            )
            crop_x, crop_y = _calculate_face_aware_crop(
                face_positions, video_w, video_h, crop_w, crop_h
            )

            reframe_method = "face_aware" if face_positions else "center_fallback"
            logger.info(
                "Reframe: %s | crop=%dx%d at (%d,%d) from %dx%d video | faces=%d",
                reframe_method, crop_w, crop_h, crop_x, crop_y,
                video_w, video_h, len(face_positions),
            )

            vf_filters.append(f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y}")
        else:
            # Fallback: center crop using expression
            vf_filters.append(f"crop=ih*9/16:ih:(iw-ih*9/16)/2:0")

        # Scale to target resolution with high-quality scaler
        vf_filters.append(f"scale={target_w}:{target_h}:flags=lanczos")
    else:
        # Letterbox/pillarbox to fit (preserve aspect ratio, no stretching)
        vf_filters.append(
            f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease"
        )
        vf_filters.append(f"pad={target_w}:{target_h}:(-1-oh)/2:(-1-ow)/2")

    # Add burned-in captions if caption file provided
    if burn_captions and srt_path and os.path.exists(srt_path):
        caption_basename = os.path.basename(srt_path)
        caption_dest = os.path.join(output_dir, caption_basename)
        if not os.path.exists(caption_dest):
            shutil.copy2(srt_path, caption_dest)

        # original_size tells libass the video resolution so subtitle
        # coordinates (font size, margins, positioning) map correctly.
        orig_w = source_width or target_w
        orig_h = source_height or target_h

        # Use basename + cwd=output_dir to avoid Windows drive-letter
        # colon escaping issues in the FFmpeg filtergraph.
        subtitle_filter = (
            f"subtitles={caption_basename}:original_size={orig_w}x{orig_h}"
        )
        vf_filters.append(subtitle_filter)
        logger.info(
            "Burned-in captions: %s (original_size=%dx%d)",
            caption_basename, orig_w, orig_h,
        )

    # Build filter string
    vf_string = ",".join(vf_filters)

    # Build FFmpeg command
    cmd = [
        ffmpeg_path,
        "-y",
        "-ss", str(start_time),
        "-t", str(duration),
        "-i", source_path,
        "-vf", vf_string,
        "-c:v", "libx264",
        "-preset", quality["preset"],
        "-crf", str(quality["crf"]),
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-af", "loudnorm=I=-14:LRA=11:TP=-1.5:linear=true",
        "-movflags", "+faststart",
        output_path,
    ]

    logger.info(
        "Rendering clip: %s -> %s (%.1fs-%.1fs, ratio=%s, crf=%s, preset=%s)",
        source_path, output_path, start_time, end_time, aspect_ratio,
        quality["crf"], quality["preset"],
    )

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd=output_dir)

    if result.returncode != 0:
        # Clean up partial output file
        if os.path.exists(output_path):
            try:
                os.remove(output_path)
            except OSError:
                pass
        logger.error("FFmpeg render failed: %s", result.stderr[-2000:])
        raise RuntimeError(
            f"FFmpeg render failed: {result.stderr.strip() or 'unknown error'}"
        )

    if not os.path.exists(output_path):
        raise RuntimeError("Render output file was not created")

    file_size = os.path.getsize(output_path)
    logger.info(
        "Render complete: %s (%.2f MB)",
        output_path,
        file_size / (1024 * 1024),
    )

    return output_path


def generate_caption_file(
    segments: list,
    output_dir: str,
    clip_id: int,
    format: str = "ass",
    video_width: Optional[int] = None,
    video_height: Optional[int] = None,
) -> str:
    """Generate a caption file (SRT or ASS) from transcript segments.

    Returns the path to the generated file.
    """
    os.makedirs(output_dir, exist_ok=True)

    if format == "ass":
        content = generate_ass(
            segments,
            video_width=video_width,
            video_height=video_height,
        )
        path = os.path.join(output_dir, f"clip_{clip_id}.ass")
        save_ass(content, path)
    else:
        from .caption_service import generate_srt, save_srt
        content = generate_srt(segments)
        path = os.path.join(output_dir, f"clip_{clip_id}.srt")
        save_srt(content, path)

    logger.info("Caption file generated: %s", path)
    return path
