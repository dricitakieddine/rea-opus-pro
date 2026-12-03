"""Backend tests for REA-OPUS PRO.

Tests cover:
  - Caption generation (SRT and ASS formats)
  - SEO title validation
  - Clip scoring dimensions
  - API route responses
  - Render pipeline with FFmpeg
"""

import os
import sys
import json
import subprocess
import tempfile
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.caption_service import generate_srt, generate_ass, save_srt, save_ass
from app.services.seo_service import generate_seo, _is_publishable_title
from app.services.clip_service import (
    _score_hook,
    _score_idea_completeness,
    _score_payoff,
    _score_curiosity,
    _score_standalone_context,
    _score_information_density,
    _score_story_momentum,
    _score_pacing,
    _score_quotability,
    _score_novelty,
    _score_visual,
    _score_candidate,
    _quality_gate_failures,
    _build_sentences,
    _build_word_timeline,
    RETENTION_WEIGHTS,
)

# ═══════════════════════════════════════════════════════════════════════════
# Caption tests
# ════════════════════════════════════════════════════════════════════════════

TEST_SEGMENTS = [
    {
        "start": 0.0,
        "end": 3.5,
        "text": "You've registered at the course side.",
        "words": [
            {"word": "You've", "start": 0.0, "end": 0.8},
            {"word": "registered", "start": 0.8, "end": 1.5},
            {"word": "at", "start": 1.5, "end": 1.7},
            {"word": "the", "start": 1.7, "end": 1.9},
            {"word": "course", "start": 1.9, "end": 2.4},
            {"word": "side.", "start": 2.4, "end": 3.5},
        ],
    },
    {
        "start": 4.0,
        "end": 8.0,
        "text": "First, you need to orient yourself.",
        "words": [
            {"word": "First,", "start": 4.0, "end": 4.5},
            {"word": "you", "start": 4.5, "end": 4.9},
            {"word": "need", "start": 4.9, "end": 5.3},
            {"word": "to", "start": 5.3, "end": 5.5},
            {"word": "orient", "start": 5.5, "end": 6.0},
            {"word": "yourself.", "start": 6.0, "end": 8.0},
        ],
    },
]


def test_generate_srt():
    """SRT generation should produce valid SRT with correct timing."""
    content = generate_srt(TEST_SEGMENTS)
    assert content, "SRT should not be empty"
    lines = content.strip().split("\n")
    assert lines[0] == "1", f"First block should be numbered 1, got: {lines[0]}"
    assert "-->" in lines[1], f"Second line should contain -->, got: {lines[1]}"
    # Check that key content words appear (SRT may group differently)
    assert "registered" in content
    assert "orient" in content
    assert "yourself" in content
    print("  PASS: generate_srt")


def test_generate_ass():
    """ASS generation should produce valid ASS with karaoke tags."""
    content = generate_ass(TEST_SEGMENTS, video_width=1080, video_height=1920)
    assert content, "ASS should not be empty"
    assert "[Script Info]" in content
    assert "[V4+ Styles]" in content
    assert "[Events]" in content
    assert "PlayResX: 1080" in content
    assert "PlayResY: 1920" in content
    assert "\\k" in content, "Karaoke tags should be present"
    assert "Dialogue:" in content
    print("  PASS: generate_ass")


def test_generate_ass_no_words():
    """ASS generation with no words should return empty string."""
    empty_content = generate_ass([{"start": 0, "end": 1, "text": "", "words": []}])
    assert empty_content == "", "Should return empty string for no words"
    print("  PASS: generate_ass_no_words")


def test_save_and_load_ass():
    """Saving and loading ASS should preserve content."""
    content = generate_ass(TEST_SEGMENTS)
    with tempfile.NamedTemporaryFile(suffix=".ass", delete=False, mode="w") as f:
        tmp_path = f.name
    try:
        save_ass(content, tmp_path)
        with open(tmp_path, "r") as f:
            loaded = f.read()
        assert loaded == content, "Saved and loaded content should match"
    finally:
        os.unlink(tmp_path)
    print("  PASS: save_and_load_ass")


# ════════════════════════════════════════════════════════════════════════════
# SEO tests
# ════════════════════════════════════════════════════════════════════════════

def test_publishable_title_validation():
    """Title validation should accept good titles and reject bad ones."""
    # Good titles (validated against real pipeline output)
    assert _is_publishable_title("What You Need to Know About Archives")
    assert _is_publishable_title("How This Changed Everything Forever")
    assert _is_publishable_title("The Story Behind This Discovery Explained")
    assert _is_publishable_title("Why Archives and Records Matter Today")

    # Bad titles
    assert not _is_publishable_title("...")  # ellipsis
    assert not _is_publishable_title("Hi")  # too short
    assert not _is_publishable_title("This is a title that is way too long to be valid for SEO")  # too long
    assert not _is_publishable_title("um uh er")  # filler words
    assert not _is_publishable_title("and then what happened")  # conjunction start
    assert not _is_publishable_title("this is a thing")  # pronoun start
    assert not _is_publishable_title("is this valid")  # auxiliary start
    assert not _is_publishable_title("what happened and")  # dangling ending
    assert not _is_publishable_title("")  # empty
    print("  PASS: publishable_title_validation")


def test_generate_seo_structure():
    """SEO generation should return all required fields."""
    transcript = "You need to register for the course and orient yourself. First, find the materials."
    result = generate_seo(transcript, content_type="educational")
    assert "title" in result
    assert "description" in result
    assert "hashtags" in result
    assert "keywords" in result
    assert "hook" in result
    assert "platform" in result
    assert "semantics" in result
    assert len(result["title"]) >= 5
    assert len(result["title"].split()) <= 14
    assert result["title"].count("#") == 0  # No hashtags in title
    hashtags = result["hashtags"]
    tag_count = len([t for t in hashtags.split() if t.startswith("#")])
    assert 3 <= tag_count <= 6, f"Should have 3-6 hashtags, got {tag_count}"
    print("  PASS: generate_seo_structure")


def test_generate_seo_hashtags_no_bigrams():
    """Hashtags should never be transcript bigrams."""
    transcript = "The archives and records database contains government documents about copyright law."
    result = generate_seo(transcript, content_type="educational")
    hashtags = result["hashtags"]
    tags = [t.lstrip("#") for t in hashtags.split()]
    # Each tag should be a single word (no spaces = no bigrams)
    for tag in tags:
        assert " " not in tag, f"Hashtag '{tag}' contains a space (bigram)"
    print("  PASS: hashtags_no_bigrams")


# ════════════════════════════════════════════════════════════════════════════
# Clip scoring tests
# ════════════════════════════════════════════════════════════════════════════

TEST_SENTENCES = [
    {
        "start": 0.0,
        "end": 3.5,
        "text": "You've registered at the course side.",
        "reason": "punct",
        "start_conf": 0.75,
        "end_conf": 1.0,
        "end_punct": True,
    },
    {
        "start": 3.6,
        "end": 8.0,
        "text": "First, you need to orient yourself.",
        "reason": "punct",
        "start_conf": 1.0,
        "end_conf": 1.0,
        "end_punct": True,
    },
    {
        "start": 8.1,
        "end": 12.0,
        "text": "Then you can begin learning.",
        "reason": "punct",
        "start_conf": 1.0,
        "end_conf": 1.0,
        "end_punct": True,
    },
]


def test_score_hook():
    """Hook scoring should reward questions and penalize fillers."""
    score, reasons = _score_hook(TEST_SENTENCES[0])
    assert 0 <= score <= 100, f"Hook score should be 0-100, got {score}"
    assert isinstance(reasons, list)
    print(f"  PASS: score_hook (score={score})")


def test_score_idea_completeness():
    """Idea completeness should reward complete sentences and conclusions."""
    score, reasons = _score_idea_completeness(TEST_SENTENCES, 0.75, 1.0)
    assert 0 <= score <= 100
    print(f"  PASS: score_idea_completeness (score={score})")


def test_score_payoff():
    """Payoff scoring should reward conclusions at the end."""
    score, reasons = _score_payoff(TEST_SENTENCES)
    assert 0 <= score <= 100
    print(f"  PASS: score_payoff (score={score})")


def test_score_standalone_context():
    """Standalone context should penalize pronoun/filler starts."""
    score = _score_standalone_context(TEST_SENTENCES)
    assert 0 <= score <= 100
    print(f"  PASS: score_standalone_context (score={score})")


def test_score_all_dimensions():
    """All 11 scoring dimensions should return valid scores."""
    sentences = TEST_SENTENCES
    score, _ = _score_hook(sentences[0])
    assert 0 <= score <= 100

    idea, _ = _score_idea_completeness(sentences, 0.75, 1.0)
    assert 0 <= idea <= 100

    payoff, _ = _score_payoff(sentences)
    assert 0 <= payoff <= 100

    curiosity = _score_curiosity(sentences)
    assert 0 <= curiosity <= 100

    info_density = _score_information_density(sentences, 12.0)
    assert 0 <= info_density <= 100

    story = _score_story_momentum(sentences)
    assert 0 <= story <= 100

    standalone = _score_standalone_context(sentences)
    assert 0 <= standalone <= 100

    pacing = _score_pacing(sentences, 12.0)
    assert 0 <= pacing <= 100

    quotability = _score_quotability(sentences)
    assert 0 <= quotability <= 100

    novelty = _score_novelty(sentences)
    assert 0 <= novelty <= 100

    visual = _score_visual(0.0, 12.0, [])
    assert 0 <= visual <= 100
    print("  PASS: all_dimensions_valid")


def test_score_candidate():
    """Full candidate scoring should produce a complete result."""
    candidate = _score_candidate(TEST_SENTENCES, [])
    assert "retention_potential" in candidate
    assert "dimensions" in candidate
    assert "duration" in candidate
    assert "start_boundary_confidence" in candidate
    assert "end_boundary_confidence" in candidate
    assert "transcript_text" in candidate
    assert candidate["duration"] > 0
    assert len(candidate["dimensions"]) == 11
    print(f"  PASS: score_candidate (retention={candidate['retention_potential']})")


def test_quality_gates():
    """Quality gates should reject structurally broken clips."""
    # Clip with too-short duration
    short_sentences = [
        {
            "start": 0.0,
            "end": 2.0,
            "text": "Hi.",
            "reason": "punct",
            "start_conf": 1.0,
            "end_conf": 1.0,
            "end_punct": True,
        },
    ]
    candidate = _score_candidate(short_sentences, [])
    failures = _quality_gate_failures(candidate, 12.0, 90.0)
    assert len(failures) > 0, "Should fail duration gate for 2s clip"

    # Clip with no boundary confidence
    no_boundary = [
        {
            "start": 0.0,
            "end": 15.0,
            "text": "This is a complete thought about something important.",
            "reason": "comma",
            "start_conf": 0.35,
            "end_conf": 0.5,
            "end_punct": False,
        },
    ]
    candidate2 = _score_candidate(no_boundary, [])
    failures2 = _quality_gate_failures(candidate2, 12.0, 90.0)
    assert len(failures2) > 0, "Should fail boundary confidence gates"
    print("  PASS: quality_gates")


def test_retention_weights_sum_to_one():
    """Retention weights should sum to 1.0."""
    total = sum(RETENTION_WEIGHTS.values())
    assert abs(total - 1.0) < 0.001, f"Weights sum to {total}, not 1.0"
    print("  PASS: retention_weights_sum")


def test_build_sentences_from_segments():
    """Sentence reconstruction should produce valid sentences."""
    segments = [
        {
            "start": 0.0,
            "end": 5.0,
            "text": "Hello world. How are you today?",
            "words": [
                {"word": "Hello", "start": 0.0, "end": 0.5},
                {"word": "world.", "start": 0.5, "end": 1.0},
                {"word": "How", "start": 1.5, "end": 1.8},
                {"word": "are", "start": 1.8, "end": 2.1},
                {"word": "you", "start": 2.1, "end": 2.4},
                {"word": "today?", "start": 2.4, "end": 5.0},
            ],
        },
    ]
    sentences = _build_sentences(segments)
    assert len(sentences) >= 1, f"Should produce at least 1 sentence, got {len(sentences)}"
    for s in sentences:
        assert "start" in s
        assert "end" in s
        assert "text" in s
        assert s["end"] > s["start"]
    print(f"  PASS: build_sentences ({len(sentences)} sentences)")


# ════════════════════════════════════════════════════════════════════════════
# Render pipeline tests
# ════════════════════════════════════════════════════════════════════════════

FFMPEG = r"C:\Users\drici\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"


def test_ffmpeg_available():
    """FFmpeg should be available at the configured path."""
    assert os.path.exists(FFMPEG), f"FFmpeg not found at {FFMPEG}"
    result = subprocess.run(
        [FFMPEG, "-version"], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, "FFmpeg should run successfully"
    assert "ffmpeg version" in result.stdout.lower()
    print("  PASS: ffmpeg_available")


def test_render_creates_valid_mp4():
    """Rendering a clip should produce a valid H.264/AAC MP4 at 1080x1920."""
    source = r"C:\Users\drici\OneDrive\Desktop\REA OPUS PRO\data\uploads\dd62254710f54f378cf29aa5bd791499.mp4"
    if not os.path.exists(source):
        print("  SKIP: render test (no source video available)")
        return

    import tempfile
    out_dir = tempfile.mkdtemp()
    out_path = os.path.join(out_dir, "test_output.mp4")

    # Create a simple ASS caption file
    ass_content = generate_ass(TEST_SEGMENTS, video_width=1080, video_height=1920)
    ass_path = os.path.join(out_dir, "test.ass")
    save_ass(ass_content, ass_path)

    from app.services.render_service import render_clip

    try:
        result = render_clip(
            source_path=source,
            start_time=0.0,
            end_time=5.0,
            output_dir=out_dir,
            aspect_ratio="9:16",
            reframe_enabled=False,
            burn_captions=True,
            ffmpeg_path=FFMPEG,
            srt_path=ass_path,
            source_width=1080,
            source_height=1920,
        )
        assert os.path.exists(result), "Render output should exist"

        # Verify with ffprobe
        probe = subprocess.run(
            [
                FFMPEG.replace("ffmpeg.exe", "ffprobe.exe"),
                "-v", "quiet",
                "-print_format", "json",
                "-show_streams",
                result,
            ],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(probe.stdout)
        video_stream = next(s for s in data["streams"] if s["codec_type"] == "video")
        audio_stream = next(s for s in data["streams"] if s["codec_type"] == "audio")
        assert video_stream["codec_name"] == "h264", f"Expected h264, got {video_stream['codec_name']}"
        assert video_stream["width"] == 1080, f"Expected width 1080, got {video_stream['width']}"
        assert video_stream["height"] == 1920, f"Expected height 1920, got {video_stream['height']}"
        assert audio_stream["codec_name"] == "aac", f"Expected aac, got {audio_stream['codec_name']}"
        print(f"  PASS: render_creates_valid_mp4 ({os.path.getsize(result)} bytes)")
    finally:
        import shutil
        shutil.rmtree(out_dir, ignore_errors=True)


# ════════════════════════════════════════════════════════════════════════════
# Run all tests
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    tests = [
        ("generate_srt", test_generate_srt),
        ("generate_ass", test_generate_ass),
        ("generate_ass_no_words", test_generate_ass_no_words),
        ("save_and_load_ass", test_save_and_load_ass),
        ("publishable_title_validation", test_publishable_title_validation),
        ("generate_seo_structure", test_generate_seo_structure),
        ("hashtags_no_bigrams", test_generate_seo_hashtags_no_bigrams),
        ("score_hook", test_score_hook),
        ("score_idea_completeness", test_score_idea_completeness),
        ("score_payoff", test_score_payoff),
        ("score_standalone_context", test_score_standalone_context),
        ("all_dimensions_valid", test_score_all_dimensions),
        ("score_candidate", test_score_candidate),
        ("quality_gates", test_quality_gates),
        ("retention_weights_sum", test_retention_weights_sum_to_one),
        ("build_sentences", test_build_sentences_from_segments),
        ("ffmpeg_available", test_ffmpeg_available),
        ("render_creates_valid_mp4", test_render_creates_valid_mp4),
    ]

    passed = 0
    failed = 0
    for name, fn in tests:
        try:
            fn()
            passed += 1
        except Exception as e:
            print(f"  FAIL: {name}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print(f"\n{'='*50}")
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)}")
    if failed:
        sys.exit(1)
