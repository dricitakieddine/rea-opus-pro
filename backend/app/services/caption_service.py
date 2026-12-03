"""Dynamic caption generation.

Supports:
  - SRT (SubRip) format
  - ASS (Advanced Substation Alpha) format
  - Burned-in captions via FFmpeg (libass)

Captions are generated from faster-whisper word-level timestamps.
"""

import logging
import re
from typing import List, Optional

logger = logging.getLogger(__name__)


def _format_srt_time(seconds: float) -> str:
    """Format seconds as SRT time string (HH:MM:SS,mmm)."""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def generate_srt(
    segments: list,
    max_chars_per_line: int = 42,
    max_lines: int = 2,
    max_duration_seconds: float = 7.0,
) -> str:
    """Generate SRT subtitle content from word-level transcript segments.

    Args:
        segments: List of word-level segment dicts from faster-whisper.
        max_chars_per_line: Maximum characters per caption line.
        max_lines: Maximum lines per caption block.
        max_duration_seconds: Maximum duration of a single caption block.

    Returns:
        SRT-formatted string.
    """
    # Build word-level entries
    all_words = []
    for seg in segments:
        for word_info in seg.get("words", []):
            all_words.append(
                {
                    "start": word_info["start"],
                    "end": word_info["end"],
                    "word": word_info["word"],
                }
            )

    if not all_words:
        return ""

    # Group words into caption blocks
    blocks = []
    current_block = []
    current_start = all_words[0]["start"]
    current_chars = 0
    current_lines = 1

    for word_entry in all_words:
        word = word_entry["word"]
        word_len = len(word) + 1  # +1 for space

        # Check if adding this word would exceed limits
        would_exceed_chars = current_chars + word_len > max_chars_per_line * max_lines
        would_exceed_duration = word_entry["end"] - current_start > max_duration_seconds
        would_exceed_lines = len(current_block) >= max_lines * 8  # Rough word count per line

        if current_block and (would_exceed_chars or would_exceed_duration or would_exceed_lines):
            # Finalize current block
            blocks.append(
                {
                    "start": current_start,
                    "end": current_block[-1]["end"],
                    "text": " ".join(w["word"].strip() for w in current_block),
                }
            )
            current_block = [word_entry]
            current_start = word_entry["start"]
            current_chars = word_len
            current_lines = 1
        else:
            current_block.append(word_entry)
            current_chars += word_len

    # Don't forget the last block
    if current_block:
        blocks.append(
            {
                "start": current_start,
                "end": current_block[-1]["end"],
                "text": " ".join(w["word"].strip() for w in current_block),
            }
        )

    # Build SRT string
    srt_lines = []
    for i, block in enumerate(blocks, 1):
        srt_lines.append(str(i))
        srt_lines.append(
            f"{_format_srt_time(block['start'])} --> {_format_srt_time(block['end'])}"
        )
        srt_lines.append(block["text"])
        srt_lines.append("")

    return "\n".join(srt_lines)


def generate_ass(
    segments: list,
    font_name: str = "Arial",
    font_size: int = 48,
    primary_color: str = "&H00FFFFFF",  # White
    secondary_color: str = "&H0000FFFF",  # Yellow/amber for karaoke highlight
    outline_color: str = "&H00000000",  # Black
    back_color: str = "&H80000000",  # Semi-transparent black shadow
    outline_width: int = 3,
    shadow_depth: int = 2,
    alignment: int = 2,  # Bottom center
    margin_v: int = 110,
    wrap_style: int = 2,  # Smart wrapping
    bold: int = 1,
    italic: int = 0,
    encoding: int = 1,
    video_width: Optional[int] = None,
    video_height: Optional[int] = None,
    karaoke: bool = True,
) -> str:
    """Generate ASS subtitle content with professional short-form styling.

    Produces TikTok/Reels/Shorts-style captions: large bold text at the
    bottom center with safe margins, black outline/shadow for readability,
    and optional karaoke word-by-word highlighting using ASS \\k tags.

    Args:
        segments: List of word-level segment dicts from faster-whisper.
        font_name: Font family name.
        font_size: Base font size. Scaled up for 1080p vertical video.
        primary_color: Main text color (ASS BGR hex).
        secondary_color: Highlight color for karaoke (ASS BGR hex).
        outline_color: Outline/stroke color.
        back_color: Shadow/background color.
        outline_width: Outline thickness in pixels.
        shadow_depth: Shadow offset depth.
        alignment: Text alignment (2 = bottom center).
        margin_v: Vertical margin from frame edge in pixels (safe zone).
        wrap_style: Wrapping mode (0 = none, 1 = smart wrap, 2 = smart wrap all lines).
        bold: Bold flag (1 = bold).
        italic: Italic flag.
        encoding: Font encoding.
        video_width: Video width for font size scaling.
        video_height: Video height for font size scaling.
        karaoke: When True, use ASS \\k karaoke tags for word-by-word highlighting.

    Returns:
        ASS-formatted string.
    """
    # Build word entries
    all_words = []
    for seg in segments:
        for word_info in seg.get("words", []):
            all_words.append(
                {
                    "start": word_info["start"],
                    "end": word_info["end"],
                    "word": word_info["word"].strip(),
                }
            )

    if not all_words:
        return ""

    # Scale font size based on video height (target 1080p reference)
    # At 1920 height, font_size=48 is comfortable for mobile viewing.
    effective_font_size = font_size
    if video_height is not None:
        effective_font_size = max(24, int(font_size * video_height / 1920))
        effective_font_size = min(72, effective_font_size)

    # Group words into short phrases (2-4 words per line) for mobile readability.
    # Each phrase gets its own dialogue entry with precise start/end timing.
    MAX_WORDS_PER_PHRASE = 4
    MAX_CHARS_PER_PHRASE = 40

    phrases = []
    current_phrase = []
    current_start = all_words[0]["start"]
    current_chars = 0

    def flush_phrase():
        nonlocal current_phrase, current_start, current_chars
        if current_phrase:
            phrases.append(
                {
                    "start": current_start,
                    "end": current_phrase[-1]["end"],
                    "words": list(current_phrase),
                }
            )
            current_phrase = []
            current_chars = 0

    for word_entry in all_words:
        word = word_entry["word"]
        word_len = len(word) + 1  # +1 for space

        would_exceed_words = len(current_phrase) >= MAX_WORDS_PER_PHRASE
        would_exceed_chars = (
            current_phrase and current_chars + word_len > MAX_CHARS_PER_PHRASE
        )

        if current_phrase and (would_exceed_words or would_exceed_chars):
            flush_phrase()
            current_start = word_entry["start"]

        current_phrase.append(word_entry)
        current_chars += word_len

        # If the word ends with sentence punctuation, end the phrase here.
        if re.search(r"[.!?][\"'’\)\]]*$", word):
            flush_phrase()
            current_start = word_entry["end"]

    flush_phrase()

    # Format ASS time
    def ass_time(seconds: float) -> str:
        t = int(seconds * 100)  # centiseconds
        h = t // 360000
        t %= 360000
        m = t // 6000
        t %= 6000
        s = t // 100
        cs = t % 100
        return f"{h:01d}:{m:02d}:{s:02d}.{cs:02d}"

    def centis(seconds: float) -> int:
        """Convert seconds to centiseconds for ASS \\k tags."""
        return max(0, int(round(seconds * 100)))

    # ASS header
    prx = video_width or 1080
    pry = video_height or 1920
    lines = [
        "[Script Info]",
        "Title: Generated Captions",
        "ScriptType: v4.00+",
        f"PlayResX: {prx}",
        f"PlayResY: {pry}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.601",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{font_name},{effective_font_size},{primary_color},{secondary_color},{outline_color},{back_color},{bold},{italic},0,0,100,100,0,0,1,{outline_width},{shadow_depth},{alignment},20,20,{margin_v},{encoding}",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for phrase in phrases:
        words = phrase["words"]
        start = phrase["start"]
        end = phrase["end"]

        if karaoke and len(words) > 1:
            # Build karaoke text: each word gets a \\k tag with its duration.
            # The first word starts highlighted; \\k values advance the highlight.
            parts = []
            prev_end = start
            for w in words:
                w_start = w["start"]
                w_end = w["end"]
                # Gap before this word (unhighlighted lead-in)
                gap_cs = centis(w_start - prev_end)
                if gap_cs > 0:
                    parts.append(f"{{\\k{gap_cs}}}")
                # Word duration in centiseconds
                dur_cs = centis(w_end - w_start)
                if dur_cs == 0:
                    dur_cs = 1  # minimum visible highlight
                parts.append(f"{{\\k{dur_cs}}}{w['word']}")
                prev_end = w_end
            text = " ".join(parts)
        else:
            text = " ".join(w["word"] for w in words)

        lines.append(
            f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{text}"
        )

    return "\n".join(lines)


def save_srt(content: str, path: str) -> str:
    """Save SRT content to file. Returns the path."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def save_ass(content: str, path: str) -> str:
    """Save ASS content to file. Returns the path."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path
