"""Independent clip detection and scoring pipeline (Phase 4.1).

This is NOT OpusClip's proprietary algorithm. It is an independent design
that scores clip candidates using observable content signals from the
transcript and scene boundaries.

Phase 4.1 design (sentence-aligned, content-driven):

  1. Reconstruct a word timeline from Whisper word timestamps.
  2. Segment the timeline into real sentences using punctuation and
     meaningful silences. Every clip boundary is therefore a real
     linguistic boundary -- never an arbitrary offset.
  3. Score each sentence for "interesting moment" potential.
  4. For each interesting sentence, build candidate ranges made of whole
     sentences before/around/after it.
  5. Score each candidate on 11 retention dimensions. Length emerges from
     the number of complete sentences, not from a 15s/25s target.
  6. Apply hard quality gates (boundaries, completeness, context, payoff,
     duration). High scores cannot rescue a structurally broken clip.
  7. Remove semantic duplicates (TF-IDF + temporal overlap).
  8. Select a diverse set by content type while keeping score order.
  9. Persist score, score vector, and content type.

Returns clips with complete score vectors for explainability.
"""

import json
import logging
import re
from collections import Counter
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from .. import crud
from . import semantic_service as sem

logger = logging.getLogger(__name__)

# ══════════════════════════════════════════════════════════════════════
# Retention scoring weights (Phase 4.1)
# Core quality dimensions dominate generic keyword matches. Sum = 1.00
# ══════════════════════════════════════════════════════════════════════

RETENTION_WEIGHTS = {
    "hook_strength": 0.20,       # Opening 3-5 seconds
    "idea_completeness": 0.15,   # Can the viewer understand the whole thought?
    "curiosity_gap": 0.10,       # Reason to keep watching
    "information_density": 0.10, # New information per second
    "story_momentum": 0.10,      # Narrative build
    "payoff_strength": 0.10,     # Quality of the actual final sentence
    "standalone_context": 0.10,  # Works without the original video
    "pacing": 0.05,
    "quotability": 0.05,
    "novelty": 0.03,
    "visual_potential": 0.02,
}

# Duration constraints -- NOT target durations.
MIN_CLIP_DURATION = 12.0
MAX_CLIP_DURATION = 90.0

# Hard quality gate thresholds
MIN_IDEA_COMPLETENESS = 45.0
MIN_STANDALONE_CONTEXT = 35.0
MIN_PAYOFF = 30.0
MIN_BOUNDARY_CONFIDENCE = 0.6

# A silence of this length is treated as a strong sentence boundary.
SILENCE_GAP = 0.85

# Break pathological run-on sentences so they can still be analysed.
MAX_SENTENCE_WORDS = 55

# ══════════════════════════════════════════════════════════════════════
# Word lists
# ══════════════════════════════════════════════════════════════════════

QUESTION_WORDS = {
    "what", "why", "how", "when", "where", "who", "which", "whose",
    "whom", "do", "does", "did", "is", "are", "was", "were", "can",
    "could", "would", "should", "will", "has", "have", "had", "may",
    "might", "shall",
}

CLAIM_WORDS = {
    "always", "never", "everyone", "nobody", "must", "should",
    "cannot", "can't", "won't", "definitely", "absolutely",
    "certainly", "obviously", "clearly", "undoubtedly", "guaranteed",
    "fact", "truth", "reality", "proof", "evidence",
}

SURPRISE_WORDS = {
    "surprisingly", "unexpectedly", "shockingly", "astonishingly",
    "amazingly", "incredibly", "unbelievably", "actually", "however",
    "nevertheless", "nonetheless", "but", "yet", "still",
}

# Common contrast words ("but", "however") appear constantly in speech and
# must not inflate novelty or create a "surprising" content type on their own.
SURPRISE_STRONG = {
    "surprisingly", "unexpectedly", "shockingly", "astonishingly",
    "amazingly", "incredibly", "unbelievably", "in fact",
    "it turns out", "turns out", "as it happens",
}

EMOTIONAL_WORDS = {
    "amazing", "incredible", "unbelievable", "shocking", "terrible",
    "wonderful", "fantastic", "horrible", "love", "hate", "fear",
    "joy", "anger", "sad", "happy", "excited", "devastated",
    "thrilled", "disappointed", "surprised", "stunned", "heartbroken",
    "furious", "ecstatic", "miserable", "terrified", "relieved",
    "tragic", "heroic", "inspiring", "moving",
}

EXPLANATION_WORDS = {
    "because", "since", "due", "owing", "example", "instance",
    "specifically", "particularly", "namely", "clarify", "explain",
    "means", "refers", "essentially", "basically", "fundamentally",
    "principle", "concept", "reason", "cause", "how", "why",
}

CONCLUSION_WORDS = {
    "conclusion", "summary", "summarize", "overall", "ultimately",
    "finally", "end", "bottom", "takeaway", "point", "therefore",
    "thus", "hence", "result", "outcome", "lesson", "moral",
    "consequently", "accordingly",
}

STORY_WORDS = {
    "story", "tale", "happened", "happens", "once", "then", "after",
    "before", "meanwhile", "suddenly", "finally", "eventually",
    "remember", "past", "day", "night", "moment", "began", "started",
}

QUOTE_WORDS = {
    "said", "says", "quote", "quoted", "according", "stated",
    "declared", "announced", "remarked", "observed", "noted",
    "mentioned", "stressed", "emphasized", "famously",
}

ADVICE_WORDS = {
    "tip", "tips", "advice", "recommend", "recommendation",
    "suggest", "suggestion", "try", "best", "worst", "top", "key",
    "important", "crucial", "essential", "mistake", "error", "avoid",
    "guide", "strategy", "method", "technique", "approach", "way",
}

CONTROVERSIAL_WORDS = {
    "controversial", "debate", "disagree", "disagreement", "argue",
    "argument", "opposing", "opposition", "criticize", "criticism",
    "challenge", "challenged", "questionable", "divisive",
    "polarizing", "divided",
}

STRONG_EMPHATIC = {
    "always", "never", "everyone", "nobody", "must", "cannot",
    "can't", "won't", "definitely", "absolutely", "certainly",
    "obviously", "clearly", "undoubtedly", "guaranteed",
}

FILLER_STARTS = {
    "um", "uh", "er", "ah", "so", "well", "like", "okay", "ok",
    "alright", "right", "basically", "actually", "literally",
    "anyway", "anyways", "yeah", "hmm", "well,", "now", "here",
    "there", "hello", "hi", "hey",
}

CONTEXT_PRONOUNS = {
    "this", "that", "these", "those", "it", "they", "them", "he",
    "she", "him", "her", "his", "hers", "its", "their", "theirs",
    "we", "us", "our", "ours", "you", "your", "yours",
}

CONJUNCTION_STARTS = {
    "and", "but", "so", "because", "or", "which", "that", "when",
    "while", "if", "then", "also", "however", "therefore", "thus",
    "yet", "although", "though", "since", "where", "whether",
}

END_CONNECTORS = {
    "and", "so", "but", "because", "which", "that", "or", "then",
    "also", "however", "therefore", "thus", "yet", "if", "when",
    "while", "as", "than", "with", "for", "to", "of", "in", "on",
}

UNRESOLVED_PHRASES = (
    "as i said", "as i mentioned", "as you can see", "as you'll see",
    "as you will see", "the other thing", "like i said", "as we said",
    "as we discussed", "as i was saying",
)

# Social / production language. A lecture recording is full of greetings,
# thanks, stage directions and audience banter. These are complete sentences
# linguistically but carry no standalone value, so they must not win.
BANTER_WORDS = {
    "thank", "thanks", "welcome", "hello", "applause",
    "laughter", "audience", "camera", "microphone", "close-up", "close up",
    "fabulous", "looking great", "good to see", "great to be",
    "congratulations", "excellent", "awesome", "folks", "everybody",
}

STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to",
    "for", "of", "with", "by", "from", "as", "is", "are", "was",
    "were", "be", "been", "being", "have", "has", "had", "do", "does",
    "did", "will", "would", "could", "should", "may", "might", "must",
    "can", "this", "that", "these", "those", "i", "you", "he", "she",
    "it", "we", "they", "me", "him", "her", "us", "them", "my", "your",
    "his", "its", "our", "their", "what", "which", "who", "when",
    "where", "why", "how", "all", "each", "every", "both", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not",
    "only", "own", "same", "so", "than", "too", "very", "just", "now",
    "then", "here", "there",
}

CONTENT_TYPES = [
    "story", "insight", "controversial", "educational", "emotional",
    "funny", "surprising", "q_and_a", "strong_opinion", "quote",
    "tutorial", "news", "motivational", "unknown",
]


# ══════════════════════════════════════════════════════════════════════
# Small helpers
# ══════════════════════════════════════════════════════════════════════

def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _words(text: str) -> List[str]:
    return text.split()


def _word_count(text: str) -> int:
    return len(text.split())


def _first_word(text: str) -> str:
    words = text.strip().split()
    if not words:
        return ""
    return words[0].lower().strip(".,!?;:\"'()[]")


def _last_word(text: str) -> str:
    words = text.strip().split()
    if not words:
        return ""
    return words[-1].lower().strip(".,!?;:\"'()[]")


def _has_any(text: str, word_set: set) -> bool:
    low = text.lower()
    return any(w in low for w in word_set)


def _content_word_ratio(text: str) -> float:
    toks = re.findall(r"\b[a-zA-Z']+\b", text.lower())
    if not toks:
        return 0.0
    content = sum(1 for t in toks if t not in STOP_WORDS and len(t) > 2)
    return content / len(toks)


def _join_words(word_dicts: List[dict]) -> str:
    """Join Whisper words into clean text with single spaces."""
    out: List[str] = []
    for w in word_dicts:
        token = (w.get("word") or "").strip()
        if not token:
            continue
        if out and re.match(r"^[,.;:!?%\)\]\}]", token):
            out[-1] += token
        elif out and re.match(r"^['’]s$", token):
            out[-1] += token
        else:
            out.append(token)
    text = " ".join(out)
    return re.sub(r"\s+", " ", text).strip()


def _sentence_has_punct(text: str) -> bool:
    return bool(re.search(r"[.!?][\"'’\)\]]*$", text.strip()))


def _has_repeated_bigram(text: str, limit: int = 16) -> bool:
    """Detect the repeated-phrase shape of an ASR stutter or cut fragment.

    Example: "science trying to scientists trying to figure out" -- "trying
    to" appears twice, which is a strong sign that the opening is garbled or
    that the audio began mid-sentence.
    """
    tokens = [
        t.lower().strip(".,!?;:\"'()[]")
        for t in text.split()
        if t.strip(".,!?;:\"'()[]")
    ][:limit]
    if len(tokens) < 4:
        return False
    trivial = {"the", "a", "an", "and", "of", "to", "in", "it", "is", "that"}
    counts: Counter = Counter(
        tuple(tokens[i:i + 2]) for i in range(len(tokens) - 1)
    )
    for bigram, count in counts.items():
        if count >= 2 and any(w not in trivial for w in bigram):
            return True
    return False


# ══════════════════════════════════════════════════════════════════════
# Sentence reconstruction from word-level timestamps
# ══════════════════════════════════════════════════════════════════════

def _build_word_timeline(segments: List[dict]) -> List[dict]:
    """Flatten Whisper segments into one ordered word timeline.

    If a segment has no word timestamps, distribute its words evenly
    across the segment so boundaries still exist.
    """
    timeline: List[dict] = []
    for seg_index, seg in enumerate(segments):
        seg_words = seg.get("words") or []
        if seg_words:
            for w in seg_words:
                token = (w.get("word") or "").strip()
                if not token:
                    continue
                timeline.append(
                    {
                        "word": token,
                        "start": float(w.get("start", seg.get("start", 0))),
                        "end": float(w.get("end", seg.get("end", 0))),
                        "segment": seg_index,
                    }
                )
            continue

        toks = (seg.get("text") or "").split()
        if not toks:
            continue
        start = float(seg.get("start", 0))
        end = float(seg.get("end", start + 0.1))
        step = max(0.02, (end - start) / len(toks))
        for k, tok in enumerate(toks):
            timeline.append(
                {
                    "word": tok,
                    "start": round(start + k * step, 3),
                    "end": round(start + (k + 1) * step, 3),
                    "segment": seg_index,
                }
            )

    timeline.sort(key=lambda w: (w["start"], w["end"]))
    return timeline


def _make_sentence(words: List[dict], reason: str) -> Optional[dict]:
    text = _join_words(words)
    if not text:
        return None

    # A strong pause after a complete-sounding clause is a real sentence
    # boundary even when ASR omitted punctuation. Add the period so the
    # transcript, SEO splitter and captions agree on the boundary -- but
    # never paper over a dangling connector.
    if (
        reason in ("silence", "end")
        and not _sentence_has_punct(text)
        and _last_word(text) not in END_CONNECTORS
        and _word_count(text) >= 4
    ):
        text = text.rstrip(" ,;:") + "."

    return {
        "start": max(0.0, words[0]["start"]),
        "end": words[-1]["end"] + 0.10,
        "text": text,
        "reason": reason,
        "end_punct": _sentence_has_punct(text),
    }


def _build_sentences(segments: List[dict]) -> List[dict]:
    """Segment the word timeline into linguistically valid sentences.

    A boundary is created by:
      - terminal punctuation (. ! ?), or
      - a meaningful silence after speech, or
      - a run-on safety cut at a comma / segment edge (medium confidence).
    """
    timeline = _build_word_timeline(segments)
    if not timeline:
        return []

    sentences: List[dict] = []
    current: List[dict] = []

    for idx, word in enumerate(timeline):
        current.append(word)

        token = word["word"]
        punct = bool(re.search(r"[.!?][\"'’\)\]]*$", token))

        if idx + 1 < len(timeline):
            gap = timeline[idx + 1]["start"] - word["end"]
        else:
            gap = 999.0

        silence = gap >= SILENCE_GAP
        run_on = len(current) >= MAX_SENTENCE_WORDS

        reason = None
        if punct:
            reason = "punct"
        elif silence:
            reason = "silence"
        elif run_on:
            reason = "comma" if token.endswith(",") else "length"

        if reason:
            sentence = _make_sentence(current, reason)
            if sentence:
                sentences.append(sentence)
            current = []

    if current:
        sentence = _make_sentence(current, "end")
        if sentence:
            sentences.append(sentence)

    # Assign boundary confidence for each sentence start/end.
    for i, sentence in enumerate(sentences):
        if i == 0:
            # The first sentence has no preceding boundary in the audio.
            # It is only usable if it clearly begins a new thought.
            first = _first_word(sentence["text"])
            starts_clean = (
                first not in FILLER_STARTS
                and first not in CONTEXT_PRONOUNS
                and first not in CONJUNCTION_STARTS
            )
            if _has_repeated_bigram(sentence["text"]):
                # A repeated phrase at the very start usually means the audio
                # began mid-sentence or the ASR output is garbled.
                sentence["start_conf"] = 0.4
            else:
                sentence["start_conf"] = 0.75 if starts_clean else 0.35
        else:
            prev_reason = sentences[i - 1]["reason"]
            sentence["start_conf"] = (
                1.0 if prev_reason in ("punct", "silence", "end") else 0.5
            )

        if sentence["reason"] in ("punct", "silence", "end"):
            sentence["end_conf"] = 1.0
        else:
            sentence["end_conf"] = 0.5

    return sentences


# ══════════════════════════════════════════════════════════════════════
# Sentence-level interest
# ══════════════════════════════════════════════════════════════════════

def _sentence_interest(text: str) -> float:
    """How likely is this sentence to be part of a high-retention moment?"""
    low = text.lower()
    first = _first_word(text)
    score = 10.0

    if "?" in text:
        score += 22
    if _has_any(low, CLAIM_WORDS):
        score += 18
    if _has_any(low, SURPRISE_STRONG):
        score += 14
    if _has_any(low, EMOTIONAL_WORDS):
        score += 12
    if _has_any(low, CONTROVERSIAL_WORDS):
        score += 14
    if _has_any(low, STORY_WORDS):
        score += 9
    if _has_any(low, ADVICE_WORDS):
        score += 8
    if _has_any(low, QUOTE_WORDS):
        score += 8
    if re.search(r"\b\d{2,}\b|\b\d+(\.\d+)?%", text):
        score += 8

    wc = _word_count(text)
    if 6 <= wc <= 32:
        score += 8
    elif wc < 4:
        score -= 12

    if first in FILLER_STARTS:
        score -= 16
    elif first in CONTEXT_PRONOUNS:
        score -= 14
    elif first in CONJUNCTION_STARTS:
        score -= 16

    if _has_any(low, BANTER_WORDS):
        score -= 18

    return _clamp(score)


# ══════════════════════════════════════════════════════════════════════
# Dimension scoring
# ══════════════════════════════════════════════════════════════════════

def _content_word_count(text: str) -> int:
    return sum(
        1
        for w in re.findall(r"\b[a-zA-Z][a-zA-Z'-]*\b", text.lower())
        if w not in STOP_WORDS and len(w) >= 3
    )


def _substance_stats(clip_sentences: List[dict]) -> Tuple[int, int, float]:
    """Count informative sentences and social/production banter hits."""
    total = len(clip_sentences)
    substantive = sum(
        1
        for s in clip_sentences
        if _content_word_count(s["text"]) >= 4 and _word_count(s["text"]) >= 7
    )
    low = " ".join(s["text"] for s in clip_sentences).lower()
    banter_hits = sum(low.count(w) for w in BANTER_WORDS)
    return substantive, banter_hits, substantive / max(1, total)


def _score_hook(first_sentence: dict) -> Tuple[float, List[str]]:
    """Score the actual opening of the clip (first spoken sentence)."""
    text = first_sentence["text"]
    low = text.lower()
    first = _first_word(text)
    wc = _word_count(text)
    reasons: List[str] = []

    score = 18.0

    if first in QUESTION_WORDS:
        score += 22
        reasons.append("opens with a question")
    if _has_any(low, CLAIM_WORDS):
        score += 18
        reasons.append("strong opening claim")
    if _has_any(low, SURPRISE_STRONG):
        score += 14
        reasons.append("surprising opening")
    if _has_any(low, EMOTIONAL_WORDS):
        score += 10
        reasons.append("emotional opening")
    if _has_any(low, STORY_WORDS):
        score += 8
        reasons.append("story setup")

    clean_start = (
        first not in FILLER_STARTS
        and first not in CONTEXT_PRONOUNS
        and first not in CONJUNCTION_STARTS
    )
    if clean_start:
        score += 14
        reasons.append("concrete opening")
    else:
        if first in FILLER_STARTS:
            score -= 28
            reasons.append("filler opening")
        elif first in CONTEXT_PRONOUNS:
            score -= 24
            reasons.append("contextless pronoun opening")
        elif first in CONJUNCTION_STARTS:
            score -= 24
            reasons.append("dependent-clause opening")

    if 6 <= wc <= 30:
        score += 8
        reasons.append("opening is concise")
    elif wc < 4:
        score -= 18
        reasons.append("opening is a fragment")

    if not first_sentence.get("end_punct") and wc < 8:
        score -= 10

    if _has_repeated_bigram(text):
        score -= 22
        reasons.append("opening repeats a phrase")

    if _has_any(low, BANTER_WORDS):
        score -= 20
        reasons.append("social/production opening")

    return _clamp(score), reasons


def _score_idea_completeness(
    clip_sentences: List[dict],
    start_conf: float,
    end_conf: float,
) -> Tuple[float, List[str]]:
    """Can a viewer understand the whole idea without the source video?"""
    reasons: List[str] = []
    n = len(clip_sentences)
    full_text = " ".join(s["text"] for s in clip_sentences)
    low = full_text.lower()
    first = _first_word(clip_sentences[0]["text"])

    score = 22.0

    complete = sum(1 for s in clip_sentences if s.get("end_punct"))
    score += 26.0 * (complete / max(1, n))
    if complete < n:
        reasons.append("some sentences lack terminal punctuation")
    else:
        reasons.append("all sentences are complete")

    if n >= 2:
        score += 12
        reasons.append("contains development beyond the opening")
    if n >= 3:
        score += 5

    if _has_any(low, EXPLANATION_WORDS):
        score += 12
        reasons.append("provides explanation")
    if _has_any(clip_sentences[-1]["text"].lower(), CONCLUSION_WORDS):
        score += 12
        reasons.append("reaches a conclusion/takeaway")

    substantive, banter_hits, substance_ratio = _substance_stats(clip_sentences)
    score += 16.0 * substance_ratio
    if substance_ratio >= 0.5:
        reasons.append("mostly substantive lines")
    elif substance_ratio < 0.4:
        score -= 15
        reasons.append("mostly non-substantive lines")
    if banter_hits >= 3:
        score -= 12
        reasons.append("social/production banter")

    if first in CONTEXT_PRONOUNS:
        score -= 22
        reasons.append("starts with an unresolved pronoun")
    elif first in FILLER_STARTS or first in CONJUNCTION_STARTS:
        score -= 20
        reasons.append("starts mid-thought")

    if any(_word_count(s["text"]) < 3 for s in clip_sentences):
        score -= 12
        reasons.append("contains a sentence fragment")

    if any(p in low for p in UNRESOLVED_PHRASES):
        score -= 10
        reasons.append("refers back to earlier context")

    if _last_word(full_text) in END_CONNECTORS:
        score -= 25
        reasons.append("ends on a connector")

    score += (start_conf - 1.0) * 10
    score += (end_conf - 1.0) * 10

    return _clamp(score), reasons


def _score_payoff(clip_sentences: List[dict]) -> Tuple[float, List[str]]:
    """Score only the real ending of the clip (last sentence)."""
    last = clip_sentences[-1]
    text = last["text"]
    low = text.lower()
    wc = _word_count(text)
    reasons: List[str] = []

    score = 12.0

    if last.get("end_punct"):
        score += 22
        reasons.append("complete final sentence")
    elif last.get("reason") in ("silence", "end"):
        score += 12
        reasons.append("clean pause after final sentence")
    else:
        score -= 12
        reasons.append("final sentence lacks a clean end")

    if _has_any(low, CONCLUSION_WORDS):
        score += 22
        reasons.append("conclusion/takeaway at the end")
    if _has_any(low, CLAIM_WORDS):
        score += 14
        reasons.append("strong closing statement")
    if _has_any(low, SURPRISE_STRONG):
        score += 14
        reasons.append("surprise at the end")
    if _has_any(low, EMOTIONAL_WORDS):
        score += 8

    if wc >= 5:
        score += 8
        reasons.append("final sentence carries substance")
    else:
        score -= 12
        reasons.append("final sentence is too short")

    if _last_word(text) in END_CONNECTORS:
        score -= 25
        reasons.append("ends on a connector/filler")

    if text.strip().endswith(("...", "…")):
        score -= 15
        reasons.append("trails off")

    return _clamp(score), reasons


def _score_curiosity(clip_sentences: List[dict]) -> float:
    text = " ".join(s["text"] for s in clip_sentences)
    low = text.lower()
    score = 8.0
    if "?" in text:
        score += 22
    if _has_any(low, SURPRISE_STRONG):
        score += 20
    if _has_any(low, CONTROVERSIAL_WORDS):
        score += 15
    if _has_any(low, {"secret", "truth", "lie", "myth", "hidden", "revealed", "exposed"}):
        score += 15
    if _has_any(low, CLAIM_WORDS):
        score += 12
    return _clamp(score)


def _score_information_density(clip_sentences: List[dict], duration: float) -> float:
    text = " ".join(s["text"] for s in clip_sentences)
    low = text.lower()
    score = 8.0
    if duration > 0:
        wpm = (_word_count(text) / duration) * 60
        if 110 <= wpm <= 190:
            score += 40
        elif 90 <= wpm < 110 or 190 < wpm <= 230:
            score += 30
        elif 70 <= wpm < 90:
            score += 18
        else:
            score += 8
    score += 30.0 * _content_word_ratio(text)
    if _has_any(low, EXPLANATION_WORDS):
        score += 12
    if re.search(r"\b\d+(\.\d+)?%?\b", text):
        score += 6
    return _clamp(score)


def _score_story_momentum(clip_sentences: List[dict]) -> float:
    text = " ".join(s["text"] for s in clip_sentences)
    low = text.lower()
    score = 5.0
    if _has_any(low, STORY_WORDS):
        score += 25
    if len(clip_sentences) >= 3:
        score += 18
    elif len(clip_sentences) == 2:
        score += 8
    if any(w in low for w in ("then", "after", "before", "finally", "eventually", "suddenly")):
        score += 12
    if _has_any(low, EMOTIONAL_WORDS):
        score += 10
    return _clamp(score)


def _score_standalone_context(clip_sentences: List[dict]) -> float:
    text = " ".join(s["text"] for s in clip_sentences)
    low = text.lower()
    first = _first_word(clip_sentences[0]["text"])
    score = 20.0

    if (
        first not in CONTEXT_PRONOUNS
        and first not in FILLER_STARTS
        and first not in CONJUNCTION_STARTS
    ):
        score += 22
    if first in CONTEXT_PRONOUNS:
        score -= 24
    elif first in FILLER_STARTS or first in CONJUNCTION_STARTS:
        score -= 20

    if any(p in low for p in UNRESOLVED_PHRASES):
        score -= 15

    # A concrete subject (proper noun beyond the sentence start) helps.
    proper_nouns = re.findall(r"\b[A-Z][a-z]{2,}\b", text)
    if len(proper_nouns) >= 1:
        score += 12
    if len(clip_sentences) >= 2:
        score += 6

    return _clamp(score)


def _score_pacing(clip_sentences: List[dict], duration: float) -> float:
    text = " ".join(s["text"] for s in clip_sentences)
    score = 35.0
    if duration > 0:
        wpm = (_word_count(text) / duration) * 60
        if 120 <= wpm <= 180:
            score += 28
        elif 100 <= wpm < 120 or 180 < wpm <= 200:
            score += 18
        else:
            score += 5
    if 2 <= len(clip_sentences) <= 6:
        score += 12
    lengths = [_word_count(s["text"]) for s in clip_sentences]
    if len(lengths) >= 2 and max(lengths) - min(lengths) >= 5:
        score += 10
    return _clamp(score)


def _score_quotability(clip_sentences: List[dict]) -> float:
    text = " ".join(s["text"] for s in clip_sentences)
    low = text.lower()
    score = 3.0
    if _has_any(low, STRONG_EMPHATIC):
        score += 22
    short_declarative = [
        s for s in clip_sentences
        if 4 <= _word_count(s["text"]) <= 20 and s.get("end_punct")
    ]
    if short_declarative:
        score += 16
    if re.search(r"\b\d+(\.\d+)?%?\b", text):
        score += 10
    if '"' in text or "“" in text:
        score += 15
    if _has_any(low, EMOTIONAL_WORDS):
        score += 10
    return _clamp(score)


def _score_novelty(clip_sentences: List[dict]) -> float:
    text = " ".join(s["text"] for s in clip_sentences)
    low = text.lower()
    score = 3.0
    if _has_any(low, SURPRISE_STRONG):
        score += 25
    if _has_any(low, CLAIM_WORDS):
        score += 15
    if re.search(r"\b\d+(\.\d+)?%?\b", text):
        score += 15
    if _has_any(low, CONTROVERSIAL_WORDS):
        score += 15
    if any(w in low for w in ("first", "new", "discovery", "invented", "breakthrough")):
        score += 10
    return _clamp(score)


def _score_visual(start_time: float, end_time: float, scenes: Optional[List[dict]]) -> float:
    if not scenes:
        return 45.0
    changes = 0
    for scene in scenes:
        scene_start = scene.get("start", 0)
        if start_time < scene_start < end_time:
            changes += 1
    if changes >= 2:
        return 70.0
    if changes == 1:
        return 60.0
    return 45.0


# ══════════════════════════════════════════════════════════════════════
# Candidate scoring and gates
# ══════════════════════════════════════════════════════════════════════

def _score_candidate(
    clip_sentences: List[dict],
    scenes: Optional[List[dict]],
) -> dict:
    start_time = clip_sentences[0]["start"]
    end_time = clip_sentences[-1]["end"]
    duration = end_time - start_time
    start_conf = clip_sentences[0]["start_conf"]
    end_conf = clip_sentences[-1]["end_conf"]

    hook, hook_reasons = _score_hook(clip_sentences[0])
    idea, idea_reasons = _score_idea_completeness(clip_sentences, start_conf, end_conf)
    payoff, payoff_reasons = _score_payoff(clip_sentences)

    dimensions = {
        "hook_strength": round(hook, 1),
        "idea_completeness": round(idea, 1),
        "curiosity_gap": round(_score_curiosity(clip_sentences), 1),
        "information_density": round(_score_information_density(clip_sentences, duration), 1),
        "story_momentum": round(_score_story_momentum(clip_sentences), 1),
        "payoff_strength": round(payoff, 1),
        "standalone_context": round(_score_standalone_context(clip_sentences), 1),
        "pacing": round(_score_pacing(clip_sentences, duration), 1),
        "quotability": round(_score_quotability(clip_sentences), 1),
        "novelty": round(_score_novelty(clip_sentences), 1),
        "visual_potential": round(_score_visual(start_time, end_time, scenes), 1),
    }

    raw_retention = sum(
        dimensions[dim] * RETENTION_WEIGHTS[dim] for dim in RETENTION_WEIGHTS
    )

    # Calibration: averaging eleven partially independent dimensions pulls
    # every result toward the middle (roughly 40-70), which hides real
    # differences between strong and weak clips. This is a monotonic stretch
    # around 50, so ranking and the meaning of 50 ("average") are preserved.
    retention = 50.0 + (raw_retention - 50.0) * 1.7

    # Prefer complete but concise clips. This is a soft preference, not a
    # target duration: a 72s story is still allowed and still wins when its
    # dimensions are strong.
    duration_penalty = 0.0
    if duration > 60.0:
        duration_penalty = min(10.0, (duration - 60.0) * 0.12)

    retention = round(_clamp(retention - duration_penalty), 1)

    reasons: List[str] = []
    reasons.extend(f"hook: {r}" for r in hook_reasons[:3])
    reasons.extend(f"idea: {r}" for r in idea_reasons[:3])
    reasons.extend(f"payoff: {r}" for r in payoff_reasons[:3])
    if duration_penalty:
        reasons.append("slightly long for short-form")

    return {
        "start_time": round(start_time, 2),
        "end_time": round(end_time, 2),
        "duration": round(duration, 2),
        "retention_potential": retention,
        "raw_retention": round(raw_retention, 2),
        "duration_penalty": round(duration_penalty, 1),
        "dimensions": dimensions,
        "reasons": reasons,
        "start_boundary_confidence": start_conf,
        "end_boundary_confidence": end_conf,
        "transcript_text": " ".join(s["text"] for s in clip_sentences),
        "sentences": clip_sentences,
    }


def _quality_gate_failures(candidate: dict, min_duration: float, max_duration: float) -> List[str]:
    """Return a list of hard-gate failures (empty means the clip passes)."""
    dims = candidate["dimensions"]
    failures: List[str] = []

    if candidate["start_boundary_confidence"] < MIN_BOUNDARY_CONFIDENCE:
        failures.append("start boundary is not a real sentence boundary")
    if candidate["end_boundary_confidence"] < MIN_BOUNDARY_CONFIDENCE:
        failures.append("end boundary is not a real sentence boundary")
    if dims["idea_completeness"] < MIN_IDEA_COMPLETENESS:
        failures.append("idea is not complete enough")
    if dims["standalone_context"] < MIN_STANDALONE_CONTEXT:
        failures.append("does not stand alone")
    if dims["payoff_strength"] < MIN_PAYOFF:
        failures.append("ending has no payoff")
    if candidate["duration"] < min_duration:
        failures.append("too short")
    if candidate["duration"] > max_duration:
        failures.append("too long")

    substantive, banter_hits, substance_ratio = _substance_stats(
        candidate["sentences"]
    )
    if substance_ratio < 0.4:
        failures.append("too little substantive content")
    if banter_hits >= 3:
        failures.append("mostly social/production banter")

    return failures


# ══════════════════════════════════════════════════════════════════════
# Content-type classification
# ══════════════════════════════════════════════════════════════════════

def _classify_content_type(clip_sentences: List[dict]) -> str:
    text = " ".join(s["text"] for s in clip_sentences)
    low = text.lower()

    if _has_any(low, {"joke", "funny", "hilarious", "laughter", "comedy", "ironic", "irony", "sarcastic"}):
        return "funny"
    if _has_any(low, CONTROVERSIAL_WORDS):
        return "controversial"
    if any(w in low for w in ("i remember", "once", "happened", "that day", "that night", "story")):
        return "story"
    if _has_any(low, ADVICE_WORDS) and any(
        w in low for w in ("how to", "tip", "tips", "recommend", "step by step", "guide", "avoid doing", "try this")
    ):
        return "tutorial"
    if "?" in text:
        return "q_and_a"
    if _has_any(low, CLAIM_WORDS) and any(w in low for w in ("i think", "i believe", "in my", "the truth is", "the fact is")):
        return "strong_opinion"
    if _has_any(low, QUOTE_WORDS):
        return "quote"
    if _has_any(low, EMOTIONAL_WORDS):
        return "emotional"
    if _has_any(low, SURPRISE_STRONG):
        return "surprising"
    if _has_any(low, EXPLANATION_WORDS):
        return "educational"
    if _has_any(low, CONCLUSION_WORDS):
        return "insight"
    if any(w in low for w in ("news", "announced", "report", "today", "yesterday")):
        return "news"
    if any(w in low for w in ("you can", "you should", "believe in", "never give up", "keep going")):
        return "motivational"
    return "unknown"


# ══════════════════════════════════════════════════════════════════════
# Semantic duplicate removal
# ══════════════════════════════════════════════════════════════════════

def _overlap_ratio(a: dict, b: dict) -> float:
    overlap = max(0.0, min(a["end_time"], b["end_time"]) - max(a["start_time"], b["start_time"]))
    shortest = min(a["duration"], b["duration"]) or 1.0
    return overlap / shortest


def _remove_semantic_duplicates(candidates: List[dict], similarity_threshold: float = 0.62) -> List[dict]:
    """Remove clips that communicate the same idea or overlap heavily."""
    if not candidates:
        return []

    ordered = sorted(candidates, key=lambda c: c["retention_potential"], reverse=True)
    vectorizer = sem._TfIdfVectorizer()
    vectors = vectorizer.fit_transform([c["transcript_text"] for c in ordered])

    selected: List[dict] = []
    selected_indices: List[int] = []

    for i, candidate in enumerate(ordered):
        duplicate = False
        for j in selected_indices:
            overlap = _overlap_ratio(candidate, ordered[j])
            similarity = sem._cosine_similarity(vectors[i], vectors[j])
            if overlap > 0.6 and similarity >= similarity_threshold:
                duplicate = True
                break
            if overlap > 0.92:
                duplicate = True
                break
        if not duplicate:
            selected.append(candidate)
            selected_indices.append(i)

    return selected


# ══════════════════════════════════════════════════════════════════════
# Diversity selection
# ══════════════════════════════════════════════════════════════════════

def _select_diverse(candidates: List[dict], max_clips: int) -> List[dict]:
    """Keep score order but avoid ten near-identical clips.

    Allows up to two clips per content type before relaxing the cap.
    """
    if not candidates:
        return []

    ordered = sorted(candidates, key=lambda c: c["retention_potential"], reverse=True)
    selected: List[dict] = []
    selected_idx: set = set()

    # Progressive relaxation: keep type diversity and low overlap when
    # possible, but never return fewer clips than the source can support.
    passes = [
        (2, 0.35),
        (3, 0.50),
        (99, 0.65),
        (99, 0.80),
        (99, 0.95),
    ]

    for cap, max_overlap in passes:
        counts: Counter = Counter(c["content_type"] for c in selected)
        for idx, candidate in enumerate(ordered):
            if len(selected) >= max_clips:
                return selected
            if idx in selected_idx:
                continue
            if counts[candidate["content_type"]] >= cap:
                continue
            if any(_overlap_ratio(candidate, s) > max_overlap for s in selected):
                continue
            selected.append(candidate)
            selected_idx.add(idx)
            counts[candidate["content_type"]] += 1

    return selected[:max_clips]


# ══════════════════════════════════════════════════════════════════════
# Main pipeline
# ══════════════════════════════════════════════════════════════════════

def detect_and_rank_clips(
    db: Session,
    project_id: int,
    scenes: list,
    transcript: dict,
    min_duration: float = MIN_CLIP_DURATION,
    max_duration: float = MAX_CLIP_DURATION,
    score_threshold: float = 38.0,
    max_clips: int = 10,
) -> list:
    """Detect clips from complete sentences and rank them by retention."""
    segments = transcript.get("segments", [])
    total_duration = float(transcript.get("duration") or 0.0)

    sentences = _build_sentences(segments)
    if not sentences:
        logger.warning("No sentences could be reconstructed from the transcript")
        return []

    if total_duration <= 0:
        total_duration = sentences[-1]["end"]

    logger.info(
        "Phase 4.1 detection: %d segments -> %d sentences (threshold=%.1f)",
        len(segments), len(sentences), score_threshold,
    )

    interests = [_sentence_interest(s["text"]) for s in sentences]

    # Anchor sentences: the most promising moments in the source.
    order = sorted(range(len(sentences)), key=lambda i: interests[i], reverse=True)
    anchors = [i for i in order if interests[i] >= 20.0][:70]
    if len(anchors) < 10:
        anchors = order[:40]

    max_start_back = 8
    max_end_forward = 18

    candidates: List[dict] = []
    seen: set = set()
    rejected = 0

    for anchor in anchors:
        for start_idx in range(max(0, anchor - max_start_back), anchor + 1):
            for end_idx in range(anchor, min(len(sentences), anchor + max_end_forward)):
                key = (start_idx, end_idx)
                if key in seen:
                    continue
                seen.add(key)

                duration = sentences[end_idx]["end"] - sentences[start_idx]["start"]
                if duration < min_duration:
                    continue
                if duration > max_duration:
                    break

                clip_sentences = sentences[start_idx : end_idx + 1]
                candidate = _score_candidate(clip_sentences, scenes)
                candidate["content_type"] = _classify_content_type(clip_sentences)

                failures = _quality_gate_failures(candidate, min_duration, max_duration)
                if failures:
                    rejected += 1
                    continue

                if candidate["retention_potential"] < score_threshold:
                    rejected += 1
                    continue

                candidates.append(candidate)

    logger.info(
        "Generated %d structurally valid candidates (%d rejected by gates/threshold)",
        len(candidates), rejected,
    )

    if not candidates:
        logger.warning("No candidates passed the quality gates")
        return []

    # Rank and prune before the O(n^2) semantic dedup. The cap must stay
    # well above max_clips: pruning the top 150 score-ranked ranges would
    # keep only variations of the same handful of regions and starve the
    # diversity pass.
    candidates.sort(key=lambda c: c["retention_potential"], reverse=True)
    candidates = candidates[:600]

    candidates = _remove_semantic_duplicates(candidates)
    logger.info("After semantic dedup: %d candidates", len(candidates))

    selected = _select_diverse(candidates, max_clips=max_clips)
    selected.sort(key=lambda c: c["retention_potential"], reverse=True)
    logger.info("Selected %d clips", len(selected))

    # ── Persist ──
    final_clips: list = []
    for candidate in selected:
        clip_in = crud.schemas.ClipCreate(
            project_id=project_id,
            start_time=candidate["start_time"],
            end_time=candidate["end_time"],
        )
        db_clip = crud.create_clip(db=db, clip_in=clip_in)

        score_vector = {
            "dimensions": candidate["dimensions"],
            "raw_retention": candidate.get("raw_retention"),
            "duration_penalty": candidate.get("duration_penalty", 0.0),
            "start_boundary_confidence": candidate["start_boundary_confidence"],
            "end_boundary_confidence": candidate["end_boundary_confidence"],
        }

        crud.update_clip_score(
            db,
            clip_id=db_clip.id,
            score=candidate["retention_potential"],
            reasons="; ".join(candidate["reasons"]),
            score_vector=json.dumps(score_vector),
        )
        crud.update_clip_transcript(
            db, clip_id=db_clip.id, transcript_text=candidate["transcript_text"]
        )
        crud.update_clip_content_type(
            db, clip_id=db_clip.id, content_type=candidate["content_type"]
        )

        final_clips.append(
            {
                "id": db_clip.id,
                "start_time": candidate["start_time"],
                "end_time": candidate["end_time"],
                "duration": candidate["duration"],
                "retention_potential": candidate["retention_potential"],
                "dimensions": candidate["dimensions"],
                "reasons": candidate["reasons"],
                "transcript_text": candidate["transcript_text"],
                "content_type": candidate["content_type"],
                "start_boundary_confidence": candidate["start_boundary_confidence"],
                "end_boundary_confidence": candidate["end_boundary_confidence"],
                "score_vector": score_vector,
            }
        )

    logger.info("Clip detection complete: %d clips persisted", len(final_clips))
    return final_clips
