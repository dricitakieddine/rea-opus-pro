"""Speech-to-text transcription using faster-whisper.

Transcribes a video file and returns word-level timestamps and full text.
Uses local CTranslate2 model -- no external API required.
"""

import logging
import os
import subprocess
import wave
from typing import List, Optional

import numpy as np

from ..config import settings

logger = logging.getLogger(__name__)

# Lazy import to avoid hard dependency at module load time
_WhisperModel = None


def _get_whisper_model():
    global _WhisperModel
    if _WhisperModel is None:
        from faster_whisper import WhisperModel
        _WhisperModel = WhisperModel
    return _WhisperModel


def _extract_audio_to_wav(video_path: str) -> str:
    """Extract audio from video using ffmpeg. Returns path to WAV file."""
    audio_path = video_path.rsplit(".", 1)[0] + "_temp_audio.wav"
    ffmpeg_cmd = [
        settings.ffmpeg_path,
        "-y",
        "-i",
        video_path,
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        audio_path,
    ]
    result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(
            f"FFmpeg audio extraction failed: {result.stderr.strip() or 'unknown error'}"
        )
    return audio_path


def _read_wav_to_numpy(wav_path: str) -> np.ndarray:
    """Read a WAV file and return a float32 numpy array normalized to [-1, 1]."""
    with wave.open(wav_path, "rb") as wf:
        n_channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        frame_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_data = wf.readframes(n_frames)

    # Convert raw bytes to numpy array
    if sample_width == 2:
        dtype = np.int16
    elif sample_width == 4:
        dtype = np.int32
    else:
        raise ValueError(f"Unsupported sample width: {sample_width}")

    audio_int = np.frombuffer(raw_data, dtype=dtype)

    # If stereo, take the mean of channels
    if n_channels > 1:
        audio_int = audio_int.reshape(-1, n_channels).mean(axis=1)

    # Normalize to [-1, 1] float32
    if dtype == np.int16:
        audio_float = audio_int.astype(np.float32) / 32768.0
    elif dtype == np.int32:
        audio_float = audio_int.astype(np.float32) / 2147483648.0
    else:
        audio_float = audio_int.astype(np.float32)

    return audio_float


def transcribe_video(
    video_path: str,
    model_size: str = "small",
    device: str = "cpu",
    compute_type: str = "int8",
) -> dict:
    """Transcribe a video file using faster-whisper.

    Returns:
        {
            "language": str,
            "text": str,                 # Full transcript
            "segments": [                # Word-level segments
                {
                    "start": float,      # Start time in seconds
                    "end": float,        # End time in seconds
                    "text": str,         # Segment text
                    "words": [           # Optional word-level timestamps
                        {"start": float, "end": float, "word": str}
                    ],
                },
                ...
            ],
        }
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    logger.info(
        "Starting transcription of %s using model=%s device=%s",
        video_path,
        model_size,
        device,
    )

    # Extract audio using ffmpeg (avoids PyAV compatibility issues)
    wav_path = _extract_audio_to_wav(video_path)

    try:
        # Read WAV into numpy array (avoids PyAV in faster-whisper)
        audio = _read_wav_to_numpy(wav_path)

        model_cls = _get_whisper_model()
        model = model_cls(model_size, device=device, compute_type=compute_type)

        # Transcribe in bounded windows. Feeding an entire hour-long lecture
        # to Whisper in one call can exhaust memory or crash the native
        # runtime; windows keep memory flat and are still exact because each
        # chunk's timestamps are offset back onto the global timeline.
        chunk_seconds = 180.0
        sample_rate = 16000
        total_samples = len(audio)
        total_duration = total_samples / sample_rate

        segments: list = []
        full_text_parts: list = []
        language = "en"
        language_probability = 0.0

        offset = 0.0
        chunk_index = 0
        while offset < total_duration:
            start_sample = int(offset * sample_rate)
            end_sample = min(total_samples, int((offset + chunk_seconds) * sample_rate))
            chunk = audio[start_sample:end_sample]
            if len(chunk) < sample_rate * 0.5:
                break

            logger.info(
                "Transcribing chunk %d: %.1f-%.1fs of %.1fs",
                chunk_index, offset, offset + len(chunk) / sample_rate, total_duration,
            )

            segments_iter, info = model.transcribe(
                chunk,
                beam_size=5,
                word_timestamps=True,
                vad_filter=True,
                condition_on_previous_text=False,
            )

            if chunk_index == 0:
                language = info.language
                language_probability = round(
                    getattr(info, "language_probability", 0.0), 3
                )

            for segment in segments_iter:
                seg_dict = {
                    "start": round(segment.start + offset, 2),
                    "end": round(segment.end + offset, 2),
                    "text": segment.text.strip(),
                    "words": [],
                }
                if segment.words:
                    for word in segment.words:
                        seg_dict["words"].append(
                            {
                                "start": round(word.start + offset, 2),
                                "end": round(word.end + offset, 2),
                                "word": word.word,
                            }
                        )
                segments.append(seg_dict)
                full_text_parts.append(segment.text.strip())

            offset += len(chunk) / sample_rate
            chunk_index += 1

        result = {
            "language": language,
            "language_probability": language_probability,
            "text": " ".join(full_text_parts),
            "segments": segments,
            "duration": round(total_duration, 2),
        }

        logger.info(
            "Transcription complete: language=%s, segments=%d, duration=%.2fs",
            result["language"],
            len(segments),
            result["duration"],
        )

        return result

    finally:
        # Clean up temp audio file
        if os.path.exists(wav_path):
            try:
                os.remove(wav_path)
            except OSError:
                pass