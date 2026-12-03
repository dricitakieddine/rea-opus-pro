"""Semantic Content Intelligence Service.

Builds a structured semantic map of the full transcript, detecting:
  - Topic boundaries and changes
  - Questions, answers, stories, explanations, arguments, conclusions
  - Strong claims, surprising information, emotional moments
  - Jokes/punchlines, controversial statements, useful advice, memorable quotes
  - Narrative structure (HOOK → CONTEXT → DEVELOPMENT → PAYOFF)

Local-first: uses TF-IDF + topic fingerprints for semantic similarity,
no external API required.
"""

import logging
import re
import math
from collections import Counter, defaultdict
from typing import Optional

logger = logging.getLogger(__name__)

# ═════════════════════════════════════════════════════════════════════
# Signal word lists
# ═════════════════════════════════════════════════════════════════════

# Words that often signal a question
QUESTION_STARTS = {
    "what", "why", "how", "when", "where", "who", "which",
    "whose", "whom", "do", "does", "did", "is", "are", "was",
    "were", "can", "could", "would", "should", "will", "has",
    "have", "had", "may", "might", "shall",
}

# Words that signal a strong claim or assertion
CLAIM_WORDS = {
    "always", "never", "everyone", "nobody", "all", "none",
    "must", "should", "will", "won't", "cannot", "can't",
    "definitely", "absolutely", "certainly", "obviously",
    "clearly", "undoubtedly", "guaranteed", "fact", "truth",
    "reality", "proof", "evidence", "study shows", "research shows",
}

# Words that signal surprise or unexpected information
SURPRISE_WORDS = {
    "surprisingly", "unexpectedly", "shockingly", "astonishingly",
    "amazingly", "incredibly", "unbelievably", "wait", "actually",
    "in fact", "as it turns out", "it turns out", "but", "however",
    "yet", "still", "nevertheless", "nonetheless",
}

# Words that signal emotional content
EMOTIONAL_WORDS = {
    "amazing", "incredible", "unbelievable", "shocking", "terrible",
    "wonderful", "fantastic", "horrible", "love", "hate", "fear",
    "joy", "anger", "sad", "happy", "excited", "devastated",
    "thrilled", "disappointed", "surprised", "stunned", "heartbroken",
    "furious", "ecstatic", "miserable", "terrified", "relieved",
    "devastating", "tragic", "heroic", "inspiring", "moving",
}

# Words that signal a story or narrative
STORY_WORDS = {
    "story", "tale", "happened", "happens", "once", "then", "after",
    "before", "meanwhile", "suddenly", "finally", "eventually",
    "therefore", "because", "so", "thus", "consequently",
    "i remember", "we remember", "back then", "in the past",
    "at that moment", "that day", "that night",
}

# Words that signal an explanation or educational content
EXPLANATION_WORDS = {
    "because", "since", "as", "due to", "owing to", "for example",
    "for instance", "such as", "specifically", "particularly",
    "in other words", "that is", "namely", "namely", "to clarify",
    "to explain", "it means", "it refers to", "essentially",
    "basically", "fundamentally", "principle", "concept",
    "how it works", "why it works", "the reason", "the cause",
}

# Words that signal a conclusion or takeaway
CONCLUSION_WORDS = {
    "in conclusion", "to conclude", "in summary", "to summarize",
    "overall", "ultimately", "finally", "in the end", "at the end",
    "bottom line", "key takeaway", "main point", "the point is",
    "therefore", "thus", "hence", "so", "result", "outcome",
    "lesson", "moral", "conclusion", "consequently", "accordingly",
}

# Words that signal controversial or debatable statements
CONTROVERSIAL_WORDS = {
    "controversial", "debate", "disagree", "disagreement", "argue",
    "argument", "opposing", "opposition", "criticize", "criticism",
    "challenge", "challenged", "question", "questionable",
    "some say", "others say", "critics argue", "supporters argue",
    "divisive", "polarizing", "split", "divided",
}

# Words that signal useful advice or tips
ADVICE_WORDS = {
    "tip", "tips", "advice", "recommend", "recommendation",
    "suggest", "suggestion", "should", "could", "try", "best",
    "worst", "top", "key", "important", "crucial", "essential",
    "mistake", "error", "avoid", "don't", "do not", "never",
    "always", "how to", "step by step", "guide", "strategy",
    "method", "technique", "approach", "way to",
}

# Words that signal a joke or punchline
JOKE_WORDS = {
    "funny", "humor", "humorous", "joke", "laugh", "laughter",
    "hilarious", "amusing", "comedy", "comedian", "punchline",
    "punch line", "ironic", "irony", "sarcastic", "sarcasm",
    "parody", "satire", "wit", "witty",
}

# Words that signal a memorable quote
QUOTE_WORDS = {
    "said", "says", "quote", "quoted", "according to", "stated",
    "declared", "announced", "remarked", "observed", "noted",
    "mentioned", "pointed out", "stressed", "emphasized",
    "once said", "famously said", "known for saying",
}

# Filler / weak openings
WEAK_OPENINGS = {
    "so", "well", "um", "uh", "like", "you", "know",
    "hello", "hi", "hey", "good", "morning", "afternoon", "evening",
    "today", "today's", "this", "that", "it's", "its", "there's",
    "here's", "i'm", "im", "we're", "were", "alright", "okay", "ok",
}

# Context-reference words
REF_WORDS = {
    "this", "that", "these", "those", "it", "they", "he", "she",
    "him", "her", "them", "his", "her", "its", "our", "their",
}

# Stop words
STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will",
    "would", "could", "should", "may", "might", "must", "can", "this",
    "that", "these", "those", "i", "you", "he", "she", "it", "we", "they",
    "me", "him", "her", "us", "them", "my", "your", "his", "her", "its",
    "our", "their", "what", "which", "who", "when", "where", "why", "how",
    "all", "each", "every", "both", "few", "more", "most", "other", "some",
    "such", "no", "nor", "not", "only", "own", "same", "so", "than", "too",
    "very", "just", "now", "then", "here", "there", "when", "where",
    "say", "said", "says", "like", "know", "think", "mean", "really",
    "actually", "basically", "literally", "kind", "sort",
}

# Content type labels
CONTENT_TYPES = [
    "story", "insight", "controversial", "educational", "emotional",
    "funny", "surprising", "question_answer", "strong_opinion",
    "quote", "tutorial", "news_current_event", "motivational",
]


# ══════════════════════════════════════════════════════════════════════
# TF-IDF vectorizer (lightweight, no sklearn dependency)
# ══════════════════════════════════════════════════════════════════════

def _tokenize(text: str) -> list:
    """Tokenize text into lowercase words, removing stop words."""
    words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
    return [w for w in words if w not in STOP_WORDS]


class _TfIdfVectorizer:
    """Minimal TF-IDF vectorizer using only Python stdlib + numpy."""

    def __init__(self):
        self.vocabulary: dict = {}  # term -> index
        self.idf: dict = {}  # term -> idf value
        self.doc_count: int = 0
        self.doc_freq: Counter = Counter()

    def fit(self, docs: list):
        """Learn vocabulary and IDF from documents."""
        self.doc_count = len(docs)
        self.doc_freq = Counter()

        for doc in docs:
            terms = set(_tokenize(doc))
            for term in terms:
                self.doc_freq[term] += 1

        # Build vocabulary
        self.vocabulary = {
            term: i for i, term in enumerate(sorted(self.doc_freq.keys()))
        }

        # Compute IDF
        for term, df in self.doc_freq.items():
            self.idf[term] = math.log((self.doc_count + 1) / (df + 1)) + 1.0

    def transform(self, docs: list) -> list:
        """Transform documents to TF-IDF vectors."""
        vectors = []
        vocab_size = len(self.vocabulary)

        for doc in docs:
            term_counts = Counter(_tokenize(doc))
            total_terms = sum(term_counts.values()) or 1

            vec = [0.0] * vocab_size
            for term, count in term_counts.items():
                if term in self.vocabulary:
                    tf = count / total_terms
                    idx = self.vocabulary[term]
                    vec[idx] = tf * self.idf.get(term, 0.0)

            vectors.append(vec)

        return vectors

    def fit_transform(self, docs: list) -> list:
        self.fit(docs)
        return self.transform(docs)


def _cosine_similarity(vec_a: list, vec_b: list) -> float:
    """Compute cosine similarity between two vectors."""
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


# ═════════════════════════════════════════════════════════════════════
# Helpers
# ═════════════════════════════════════════════════════════════════════

def _split_into_sentences(text: str) -> list:
    """Split text into sentences using punctuation."""
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip())
    return [s.strip() for s in sentences if s.strip()]


def _count_words(text: str) -> int:
    return len(text.split())


def _has_word_category(text: str, word_set: set) -> bool:
    """Check if text contains any word from the given set."""
    text_lower = text.lower()
    return any(w in text_lower for w in word_set)


def _starts_with(text: str, word_set: set) -> bool:
    """Check if text starts with a word from the given set."""
    first_word = text.strip().split()[0].lower() if text.strip() else ""
    return first_word in word_set


def _is_weak_opening(text: str) -> bool:
    """Check if text starts with a weak/generic opening."""
    return _starts_with(text, WEAK_OPENINGS)


def _starts_with_reference(text: str) -> bool:
    """Check if text starts with a context-reference word."""
    return _starts_with(text, REF_WORDS)


def _clean_sentence(sentence: str) -> str:
    """Remove leading filler words from a sentence."""
    s = sentence.strip()
    words = s.split()
    while words and words[0].lower() in WEAK_OPENINGS:
        words = words[1:]
    if not words:
        return s
    return " ".join(words)


# ═════════════════════════════════════════════════════════════════════
# Semantic Content Map
# ═════════════════════════════════════════════════════════════════════

class ContentUnit:
    """A semantic unit of content within the transcript."""

    def __init__(
        self,
        start_time: float,
        end_time: float,
        text: str,
        sentences: list,
        topic_id: int = -1,
    ):
        self.start_time = start_time
        self.end_time = end_time
        self.text = text
        self.sentences = sentences  # list of sentence strings
        self.topic_id = topic_id

        # Detected features
        self.is_question = False
        self.is_answer = False
        self.is_story = False
        self.is_explanation = False
        self.is_argument = False
        self.is_conclusion = False
        self.is_strong_claim = False
        self.is_surprising = False
        self.is_emotional = False
        self.is_controversial = False
        self.is_advice = False
        self.is_funny = False
        self.is_quote = False

        # Narrative role
        self.narrative_role = None  # "hook", "context", "development", "payoff"

        # Content type
        self.content_type = None  # one of CONTENT_TYPES

        # Semantic similarity vector (computed later)
        self.vector = None

    def detect_features(self):
        """Detect semantic features of this content unit."""
        text_lower = self.text.lower()

        # Question detection
        self.is_question = (
            "?" in self.text
            or _starts_with(self.text, QUESTION_STARTS)
            or _has_word_category(self.text, QUESTION_STARTS)
        )

        # Answer detection (often follows a question, contains explanatory language)
        self.is_answer = _has_word_category(self.text, EXPLANATION_WORDS) and not self.is_question

        # Story detection
        self.is_story = _has_word_category(self.text, STORY_WORDS)

        # Explanation detection
        self.is_explanation = _has_word_category(self.text, EXPLANATION_WORDS)

        # Argument detection (claims + controversial language)
        self.is_argument = (
            _has_word_category(self.text, CLAIM_WORDS)
            or _has_word_category(self.text, CONTROVERSIAL_WORDS)
        )

        # Conclusion detection
        self.is_conclusion = _has_word_category(self.text, CONCLUSION_WORDS)

        # Strong claim detection
        self.is_strong_claim = _has_word_category(self.text, CLAIM_WORDS)

        # Surprise detection
        self.is_surprising = _has_word_category(self.text, SURPRISE_WORDS)

        # Emotional detection
        self.is_emotional = _has_word_category(self.text, EMOTIONAL_WORDS)

        # Controversial detection
        self.is_controversial = _has_word_category(self.text, CONTROVERSIAL_WORDS)

        # Advice detection
        self.is_advice = _has_word_category(self.text, ADVICE_WORDS)

        # Funny detection
        self.is_funny = _has_word_category(self.text, JOKE_WORDS)

        # Quote detection
        self.is_quote = _has_word_category(self.text, QUOTE_WORDS) or '"' in self.text

        # Classify content type
        self.content_type = _classify_content_type(self)

    def assign_narrative_role(self, role: str):
        """Assign a narrative role to this unit."""
        self.narrative_role = role


def _classify_content_type(unit: ContentUnit) -> str:
    """Classify a content unit into a content type."""
    if unit.is_funny:
        return "funny"
    if unit.is_surprising:
        return "surprising"
    if unit.is_controversial:
        return "controversial"
    if unit.is_strong_claim:
        return "strong_opinion"
    if unit.is_quote:
        return "quote"
    if unit.is_story:
        return "story"
    if unit.is_advice:
        return "tutorial"
    if unit.is_question:
        return "question_answer"
    if unit.is_emotional:
        return "emotional"
    if unit.is_explanation or unit.is_argument:
        return "educational"
    if unit.is_conclusion:
        return "insight"
    if unit.is_answer:
        return "insight"
    return "insight"


def _detect_topic_boundaries(
    segments: list, similarity_threshold: float = 0.25
) -> list:
    """Detect topic boundaries in the transcript using TF-IDF similarity.

    Splits the transcript into segments and detects where the topic changes
    significantly. Returns a list of topic IDs for each segment.
    """
    if not segments:
        return []

    # Extract text from segments
    texts = [seg.get("text", "") for seg in segments]

    # Compute TF-IDF vectors
    vectorizer = _TfIdfVectorizer()
    vectors = vectorizer.fit_transform(texts)

    # Compute adjacent segment similarities
    topic_ids = [0]
    current_topic = 0

    for i in range(1, len(vectors)):
        sim = _cosine_similarity(vectors[i - 1], vectors[i])
        if sim < similarity_threshold:
            current_topic += 1
        topic_ids.append(current_topic)

    return topic_ids


def build_semantic_content_map(transcript: dict) -> dict:
    """Build a semantic content map from a transcript.

    Args:
        transcript: Dict with "segments", "text", "duration" keys.
            Each segment has "start", "end", "text", optionally "words".

    Returns:
        {
            "units": [ContentUnit, ...],
            "topics": {topic_id: {"start": float, "end": float, "text": str}},
            "topic_boundaries": [float, ...],
            "questions": [ContentUnit, ...],
            "answers": [ContentUnit, ...],
            "stories": [ContentUnit, ...],
            "explanations": [ContentUnit, ...],
            "arguments": [ContentUnit, ...],
            "conclusions": [ContentUnit, ...],
            "strong_claims": [ContentUnit, ...],
            "surprising_moments": [ContentUnit, ...],
            "emotional_moments": [ContentUnit, ...],
            "controversial_moments": [ContentUnit, ...],
            "advice_moments": [ContentUnit, ...],
            "funny_moments": [ContentUnit, ...],
            "quote_moments": [ContentUnit, ...],
            "vectors": list,  # TF-IDF vectors for each unit
            "vectorizer": _TfIdfVectorizer,
        }
    """
    segments = transcript.get("segments", [])
    full_text = transcript.get("text", "")

    if not segments:
        return {
            "units": [],
            "topics": {},
            "topic_boundaries": [],
            "questions": [],
            "answers": [],
            "stories": [],
            "explanations": [],
            "arguments": [],
            "conclusions": [],
            "strong_claims": [],
            "surprising_moments": [],
            "emotional_moments": [],
            "controversial_moments": [],
            "advice_moments": [],
            "funny_moments": [],
            "quote_moments": [],
            "vectors": [],
            "vectorizer": None,
        }

    # Detect topic boundaries
    topic_ids = _detect_topic_boundaries(segments)

    # Build content units
    units = []
    for i, seg in enumerate(segments):
        start = seg.get("start", 0)
        end = seg.get("end", 0)
        text = seg.get("text", "")
        sentences = _split_into_sentences(text)

        unit = ContentUnit(
            start_time=start,
            end_time=end,
            text=text,
            sentences=sentences,
            topic_id=topic_ids[i],
        )
        unit.detect_features()
        units.append(unit)

    # Compute TF-IDF vectors for semantic similarity
    texts = [u.text for u in units]
    vectorizer = _TfIdfVectorizer()
    vectors = vectorizer.fit_transform(texts)
    for i, unit in enumerate(units):
        unit.vector = vectors[i]

    # Group units by topic
    topics = {}
    for unit in units:
        tid = unit.topic_id
        if tid not in topics:
            topics[tid] = {
                "start": unit.start_time,
                "end": unit.end_time,
                "text": unit.text,
                "units": [],
            }
        else:
            topics[tid]["end"] = unit.end_time
            topics[tid]["text"] += " " + unit.text
        topics[tid]["units"].append(unit)

    # Detect topic boundaries (times where topic changes)
    topic_boundaries = []
    for i in range(1, len(units)):
        if units[i].topic_id != units[i - 1].topic_id:
            topic_boundaries.append(units[i].start_time)

    # Categorize units by feature
    categories = {
        "questions": [],
        "answers": [],
        "stories": [],
        "explanations": [],
        "arguments": [],
        "conclusions": [],
        "strong_claims": [],
        "surprising_moments": [],
        "emotional_moments": [],
        "controversial_moments": [],
        "advice_moments": [],
        "funny_moments": [],
        "quote_moments": [],
    }

    for unit in units:
        if unit.is_question:
            categories["questions"].append(unit)
        if unit.is_answer:
            categories["answers"].append(unit)
        if unit.is_story:
            categories["stories"].append(unit)
        if unit.is_explanation:
            categories["explanations"].append(unit)
        if unit.is_argument:
            categories["arguments"].append(unit)
        if unit.is_conclusion:
            categories["conclusions"].append(unit)
        if unit.is_strong_claim:
            categories["strong_claims"].append(unit)
        if unit.is_surprising:
            categories["surprising_moments"].append(unit)
        if unit.is_emotional:
            categories["emotional_moments"].append(unit)
        if unit.is_controversial:
            categories["controversial_moments"].append(unit)
        if unit.is_advice:
            categories["advice_moments"].append(unit)
        if unit.is_funny:
            categories["funny_moments"].append(unit)
        if unit.is_quote:
            categories["quote_moments"].append(unit)

    return {
        "units": units,
        "topics": topics,
        "topic_boundaries": topic_boundaries,
        "vectors": vectors,
        "vectorizer": vectorizer,
        **categories,
    }


def _semantic_similarity(unit_a: ContentUnit, unit_b: ContentUnit) -> float:
    """Compute semantic similarity between two content units."""
    if unit_a.vector is None or unit_b.vector is None:
        return 0.0
    return _cosine_similarity(unit_a.vector, unit_b.vector)


def find_semantic_duplicates(
    units: list, similarity_threshold: float = 0.6
) -> list:
    """Find pairs of semantically similar content units.

    Returns list of (unit_a, unit_b, similarity) tuples.
    """
    duplicates = []
    for i in range(len(units)):
        for j in range(i + 1, len(units)):
            sim = _semantic_similarity(units[i], units[j])
            if sim >= similarity_threshold:
                duplicates.append((units[i], units[j], sim))
    return duplicates


# ═════════════════════════════════════════════════════════════════════
# Narrative Structure Detection
# ═════════════════════════════════════════════════════════════════════

def assign_narrative_roles(units: list) -> list:
    """Assign narrative roles (hook, context, development, payoff) to units.

    Uses heuristics:
    - hook: strong opening, question, surprising, emotional start of a topic
    - context: explanatory, background-setting units
    - development: story building, argument development, explanation
    - payoff: conclusion, strong claim, surprise payoff, answer
    """
    if not units:
        return units

    # First unit of each topic is a potential hook
    topic_start_units = {}
    for unit in units:
        tid = unit.topic_id
        if tid not in topic_start_units:
            topic_start_units[tid] = unit

    for unit in units:
        # Determine role based on features
        if unit.is_question or unit.is_surprising or unit.is_emotional:
            # Could be a hook
            if unit is topic_start_units.get(unit.topic_id):
                unit.assign_narrative_role("hook")
            elif unit.is_surprising or unit.is_strong_claim:
                unit.assign_narrative_role("payoff")
            else:
                unit.assign_narrative_role("development")
        elif unit.is_conclusion or unit.is_answer:
            unit.assign_narrative_role("payoff")
        elif unit.is_explanation or unit.is_argument:
            unit.assign_narrative_role("development")
        elif unit.is_story:
            unit.assign_narrative_role("development")
        elif unit.is_strong_claim:
            unit.assign_narrative_role("payoff")
        else:
            unit.assign_narrative_role("context")

    return units


def find_narrative_arc(
    units: list, min_hook_score: float = 0.3
) -> list:
    """Find narrative arcs (hook → context → development → payoff) in units.

    Returns list of arcs, each containing:
        {
            "hook": ContentUnit or None,
            "context": [ContentUnit, ...],
            "development": [ContentUnit, ...],
            "payoff": ContentUnit or None,
            "start_time": float,
            "end_time": float,
        }
    """
    if not units:
        return []

    arcs = []
    i = 0

    while i < len(units):
        unit = units[i]

        # Look for a hook
        if unit.narrative_role == "hook" or unit.is_question or unit.is_surprising:
            arc_start = i
            hook = unit
            context = []
            development = []
            payoff = None

            j = i + 1
            while j < len(units):
                next_unit = units[j]

                # If we hit another hook, end this arc
                if next_unit.narrative_role == "hook" and j > i + 1:
                    break

                if next_unit.narrative_role == "context":
                    context.append(next_unit)
                elif next_unit.narrative_role == "development":
                    development.append(next_unit)
                elif next_unit.narrative_role == "payoff":
                    payoff = next_unit
                    j += 1
                    break
                else:
                    # Unknown role, treat as development
                    development.append(next_unit)

                j += 1

            arc = {
                "hook": hook,
                "context": context,
                "development": development,
                "payoff": payoff,
                "start_time": hook.start_time,
                "end_time": (payoff.end_time if payoff else
                             (development[-1].end_time if development else
                              (context[-1].end_time if context else hook.end_time))),
            }
            arcs.append(arc)
            i = j
        else:
            i += 1

    return arcs


# ═════════════════════════════════════════════════════════════════════
# "Would I keep watching?" evaluation
# ═════════════════════════════════════════════════════════════════════

def evaluate_retention_checkpoints(
    clip_text: str, clip_start: float, clip_end: float,
    transcript_segments: list,
) -> dict:
    """Evaluate a clip at key retention checkpoints.

    Returns scores for:
        - first_3_seconds: Would this make a viewer pause?
        - first_10_seconds: Is there a reason to continue?
        - middle: Is new information being delivered?
        - ending: Is there a payoff?
        - after_ending: Does the viewer feel it was worth watching?
    """
    # Get sentences from the clip
    sentences = _split_into_sentences(clip_text)
    if not sentences:
        return {
            "first_3_seconds": 0.0,
            "first_10_seconds": 0.0,
            "middle": 0.0,
            "ending": 0.0,
            "after_ending": 0.0,
            "reasons": [],
        }

    reasons = []

    # ── First 3 seconds (first sentence or first ~25 words) ──
    first_part = " ".join(sentences[:1])
    first_words = first_part.split()[:25]
    first_3_text = " ".join(first_words)

    first_3_score = 0.0
    first_word = first_3_text.split()[0].lower() if first_3_text.split() else ""

    if first_word in QUESTION_STARTS:
        first_3_score += 30
        reasons.append("opens with question")
    if _has_word_category(first_3_text, CLAIM_WORDS):
        first_3_score += 25
        reasons.append("strong opening claim")
    if _has_word_category(first_3_text, SURPRISE_WORDS):
        first_3_score += 20
        reasons.append("surprising opening")
    if _has_word_category(first_3_text, EMOTIONAL_WORDS):
        first_3_score += 15
        reasons.append("emotional opening")
    if _is_weak_opening(first_3_text):
        first_3_score -= 20
        reasons.append("weak/filler opening")
    if _starts_with_reference(first_3_text):
        first_3_score -= 15
        reasons.append("references previous context")

    first_3_score = max(0.0, min(100.0, first_3_score))

    # ── First 10 seconds (first 2-3 sentences) ──
    first_10_text = " ".join(sentences[:3])
    first_10_score = 0.0

    if "?" in first_10_text:
        first_10_score += 20
        reasons.append("contains question in first 10s")
    if _has_word_category(first_10_text, CLAIM_WORDS):
        first_10_score += 20
        reasons.append("strong statement in first 10s")
    if _has_word_category(first_10_text, EMOTIONAL_WORDS):
        first_10_score += 15
        reasons.append("emotional content in first 10s")
    if _has_word_category(first_10_text, STORY_WORDS):
        first_10_score += 15
        reasons.append("story elements in first 10s")

    # Word density (information per second)
    duration_10s = min(10.0, clip_end - clip_start)
    if duration_10s > 0:
        wpm = (_count_words(first_10_text) / duration_10s) * 60
        if 110 <= wpm <= 190:
            first_10_score += 15
        elif wpm < 80:
            first_10_score -= 10

    first_10_score = max(0.0, min(100.0, first_10_score))

    # ── Middle (is new information being delivered?) ──
    middle_text = " ".join(sentences[1:-1]) if len(sentences) > 2 else ""
    middle_score = 0.0

    if middle_text:
        if _has_word_category(middle_text, EXPLANATION_WORDS):
            middle_score += 25
            reasons.append("explanation in middle")
        if _has_word_category(middle_text, STORY_WORDS):
            middle_score += 20
            reasons.append("story development in middle")
        if _has_word_category(middle_text, CLAIM_WORDS):
            middle_score += 20
            reasons.append("claims in middle")
        if _has_word_category(middle_text, ADVICE_WORDS):
            middle_score += 15
            reasons.append("useful advice in middle")
    else:
        middle_score = 10.0  # Short clip, middle is minimal

    middle_score = max(0.0, min(100.0, middle_score))

    # ── Ending (is there a payoff?) ──
    ending_text = sentences[-1] if sentences else ""
    ending_score = 0.0

    if ending_text:
        if _has_word_category(ending_text, CONCLUSION_WORDS):
            ending_score += 30
            reasons.append("conclusion at end")
        if _has_word_category(ending_text, CLAIM_WORDS):
            ending_score += 25
            reasons.append("strong statement at end")
        if _has_word_category(ending_text, SURPRISE_WORDS):
            ending_score += 20
            reasons.append("surprise at end")
        if ending_text.strip().endswith((".", "!", "?")):
            ending_score += 10
            reasons.append("clean ending")
        else:
            ending_score -= 10
            reasons.append("abrupt ending")
    else:
        ending_score = 0.0

    ending_score = max(0.0, min(100.0, ending_score))

    # ── After ending (worth watching?) ──
    # Based on completeness: does the clip feel complete?
    after_ending_score = 0.0
    full_clip_ends_cleanly = clip_text.strip().endswith((".", "!", "?"))
    if full_clip_ends_cleanly:
        after_ending_score += 40
        reasons.append("complete thought")
    if _has_word_category(clip_text, CONCLUSION_WORDS):
        after_ending_score += 30
        reasons.append("has takeaway/conclusion")
    if _has_word_category(clip_text, ADVICE_WORDS):
        after_ending_score += 20
        reasons.append("has useful advice")
    if _has_word_category(clip_text, EMOTIONAL_WORDS):
        after_ending_score += 10
        reasons.append("emotional resonance")

    after_ending_score = max(0.0, min(100.0, after_ending_score))

    return {
        "first_3_seconds": round(first_3_score, 1),
        "first_10_seconds": round(first_10_score, 1),
        "middle": round(middle_score, 1),
        "ending": round(ending_score, 1),
        "after_ending": round(after_ending_score, 1),
        "reasons": reasons,
    }

