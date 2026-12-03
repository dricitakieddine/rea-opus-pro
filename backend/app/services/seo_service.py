"""SEO title, description, hook and hashtag generation (Phase 4.1).

Independent design -- not OpusClip's proprietary algorithm.

Guiding rule: a boring but correct title is better than an
impressive-looking fragment.

Titles are only accepted when they are a complete, grammatical,
standalone sentence of 5-14 words. If no sentence qualifies, a descriptive
title is built from the clip's actual topics.

Hashtags come from a curated topic lexicon, never from transcript bigrams,
so tags such as #happenedalso or #serveentire cannot be produced.
"""

import logging
import re
from collections import Counter
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------
# Word lists
# ---------------------------------------------------------------------

STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will",
    "would", "could", "should", "may", "might", "must", "can", "this",
    "that", "these", "those", "i", "you", "he", "she", "it", "we", "they",
    "me", "him", "her", "us", "them", "my", "your", "his", "its", "our",
    "their", "what", "which", "who", "when", "where", "why", "how", "all",
    "each", "every", "both", "few", "more", "most", "other", "some",
    "such", "no", "nor", "not", "only", "own", "same", "so", "than",
    "too", "very", "just", "now", "then", "here", "there", "also",
}

QUESTION_WORDS = {
    "what", "why", "how", "when", "where", "who", "which", "whose",
    "whom", "do", "does", "did", "is", "are", "was", "were", "can",
    "could", "would", "should", "will", "has", "have", "had",
}

# Openings that make a title look like a mid-sentence fragment.
FRAGMENT_STARTS = {
    "which", "that", "who", "whom", "whose", "where", "when", "while",
    "if", "because", "although", "though", "unless", "since", "as",
    "then", "also", "however", "therefore", "thus", "yet", "and", "but",
    "or", "so",
}

# Contextless pronoun openings are not standalone titles.
PRONOUN_STARTS = {
    "this", "that", "these", "those", "it", "they", "them", "he",
    "she", "him", "her", "his", "hers", "its", "their", "we", "us",
    "our", "ours", "you", "your", "i",
}

FILLER_WORDS = {
    "um", "uh", "er", "ah", "hmm", "erm", "uhh", "umm",
    "basically", "literally", "anyway", "anyways",
}

# Titles must not begin with a bare auxiliary/modal verb: that is the shape
# of a fragment such as "Won't have enough disk space".
FORBIDDEN_STARTS = {
    "is", "are", "was", "were", "am", "be", "been", "being",
    "do", "does", "did", "have", "has", "had",
    "will", "would", "should", "could", "can", "may", "might", "must",
    "won't", "can't", "don't", "doesn't", "didn't", "isn't", "aren't",
    "wasn't", "weren't", "shan't", "shouldn't", "wouldn't", "couldn't",
}

# Trailing words that mean the sentence was cut mid-thought.
DANGLING_ENDINGS = {
    "and", "or", "but", "so", "because", "which", "that", "who", "whom",
    "whose", "when", "where", "while", "if", "then", "than", "as",
    "with", "for", "to", "of", "in", "on", "at", "by", "from", "the",
    "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "must", "can", "very", "just", "also",
}

STRONG_WORDS = {
    "always", "never", "everyone", "nobody", "must", "should", "cannot",
    "can't", "won't", "definitely", "absolutely", "certainly",
    "obviously", "clearly", "undoubtedly", "guaranteed", "fact",
    "truth", "reality", "proof", "evidence",
}

EMOTIONAL_WORDS = {
    "amazing", "incredible", "unbelievable", "shocking", "terrible",
    "wonderful", "fantastic", "horrible", "love", "hate", "fear",
    "joy", "anger", "sad", "happy", "excited", "devastated",
    "thrilled", "disappointed", "surprised", "stunned", "heartbroken",
    "furious", "ecstatic", "miserable", "terrified", "relieved",
}

CURIOSITY_WORDS = {
    "secret", "truth", "lie", "myth", "hidden", "revealed", "exposed",
    "shocking", "surprising", "unexpected", "nobody", "everyone",
}

# Narrower than STRONG_WORDS: words that make a sentence headline-worthy.
# Common modals such as "should" or "will" are deliberately excluded because
# they appear in ordinary lecture prose and do not make a good title.
TITLE_STRONG = {
    "always", "never", "everyone", "nobody", "must", "cannot", "can't",
    "won't", "definitely", "absolutely", "proven", "fact", "truth",
    "reality", "evidence", "impossible", "essential", "critical",
}

# ---------------------------------------------------------------------
# Topic lexicon: keyword -> meaningful hashtag(s)
# ---------------------------------------------------------------------

TOPIC_RULES = [
    ({"copyright", "intellectual property", "licensing", "license"}, ["Copyright", "IntellectualProperty"]),
    ({"archive", "archives", "registry", "register", "records", "record"}, ["Archives", "Records"]),
    ({"database", "databases", "dataset", "data"}, ["Data", "Databases"]),
    ({"government", "congress", "senate", "legislative", "federal", "committee", "representative"}, ["Government", "Politics"]),
    ({"law", "legal", "court", "constitution", "policy", "statute", "regulation"}, ["Law", "Policy"]),
    ({"internet", "website", "online", "web", "digital", "computer", "software", "technology", "code", "machine"}, ["Technology", "Internet"]),
    ({"history", "historical", "past", "century", "ancient", "archive"}, ["History"]),
    ({"money", "business", "economy", "market", "finance", "invest", "price", "cost"}, ["Business", "Finance"]),
    ({"education", "school", "student", "learn", "teach", "university", "lecture", "library"}, ["Education", "Learning"]),
    ({"health", "medical", "doctor", "medicine", "hospital", "disease"}, ["Health"]),
    ({"science", "research", "study", "evidence", "experiment"}, ["Science", "Research"]),
    ({"art", "music", "film", "book", "literature", "culture"}, ["Arts", "Culture"]),
    ({"freedom", "rights", "democracy", "vote", "citizen", "public"}, ["Democracy", "Rights"]),
    ({"privacy", "security", "surveillance", "safety"}, ["Privacy", "Security"]),
    ({"media", "news", "journalism", "press", "report"}, ["Media", "Journalism"]),
    ({"environment", "climate", "energy", "nature"}, ["Environment", "Climate"]),
]

# Category tags used only when the topic lexicon yields fewer than three.
CATEGORY_TAGS = {
    "educational": ["Education", "Knowledge"],
    "insight": ["Ideas", "Perspective"],
    "story": ["Storytelling", "TrueStory"],
    "surprising": ["Facts", "DidYouKnow"],
    "controversial": ["Debate", "Opinion"],
    "q_and_a": ["Questions", "Discussion"],
    "strong_opinion": ["Opinion", "Perspective"],
    "tutorial": ["HowTo", "Tips"],
    "emotional": ["RealTalk", "Emotion"],
    "funny": ["Humor", "Comedy"],
    "news": ["News", "CurrentEvents"],
    "motivational": ["Motivation", "Inspiration"],
    "quote": ["Quotes", "Wisdom"],
    "unknown": ["Discussion", "Ideas"],
}

FALLBACK_TAGS = ["Learning", "Information", "Conversation"]

# Every tag the generator is allowed to emit. Used by validation/tests to
# guarantee that transcript bigrams can never leak into hashtags.
ALLOWED_HASHTAGS = (
    {tag for _, tags in TOPIC_RULES for tag in tags}
    | {tag for tags in CATEGORY_TAGS.values() for tag in tags}
    | set(FALLBACK_TAGS)
)


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _words(text: str) -> List[str]:
    return text.split()


def _first_word(text: str) -> str:
    parts = text.strip().split()
    if not parts:
        return ""
    return parts[0].lower().strip(".,!?;:\"'()[]")


def _last_word(text: str) -> str:
    parts = text.strip().split()
    if not parts:
        return ""
    return parts[-1].lower().strip(".,!?;:\"'()[]")


def _content_words(text: str) -> List[str]:
    return [
        w for w in re.findall(r"\b[a-zA-Z']+\b", text.lower())
        if w not in STOP_WORDS and len(w) > 2
    ]


def _has_any(text: str, word_set: set) -> bool:
    low = text.lower()
    return any(w in low for w in word_set)


def _split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _strip_terminal(text: str) -> str:
    return text.strip().rstrip(".!?").strip()


def _capitalize(text: str) -> str:
    if not text:
        return text
    return text[0].upper() + text[1:]


def _clean_opening(text: str) -> str:
    """Remove leading fillers/discourse markers without breaking grammar."""
    parts = text.strip().split()
    while parts and parts[0].lower().strip(".,!?") in {"um", "uh", "er", "ah", "hmm", "okay", "ok", "alright", "basically", "actually", "literally", "anyway", "anyways", "yeah", "well", "like"}:
        parts = parts[1:]
    return " ".join(parts).strip()


def _trim_at_word_boundary(text: str, max_words: int) -> str:
    parts = text.split()
    if len(parts) <= max_words:
        return text
    trimmed = parts[:max_words]
    while trimmed and trimmed[-1].lower().strip(".,!?") in DANGLING_ENDINGS:
        trimmed.pop()
    return " ".join(trimmed)


def _looks_repetitive(text: str) -> bool:
    parts = [p.lower().strip(".,!?") for p in text.split()]
    for i in range(len(parts) - 1):
        if parts[i] and parts[i] == parts[i + 1]:
            return True
    # Detect a repeated bigram as well (ASR stutter).
    for i in range(len(parts) - 3):
        if parts[i:i + 2] == parts[i + 2:i + 4]:
            return True
    # Detect a content word repeated inside a short window, which is the
    # usual shape of an ASR stutter ("could you could the witnesses").
    ignore = {
        "the", "a", "an", "and", "to", "of", "in", "on", "at", "for",
        "is", "are", "was", "were", "it", "that", "this", "we", "you",
    }
    for i, word in enumerate(parts):
        if not word or word in ignore:
            continue
        if word in parts[i + 1:i + 4]:
            return True
    return False


TITLE_BAD_PHRASES = (
    "i mean", "you know", "kind of", "sort of", "as you can see",
    "as i said", "as we said", "like i said", "the other thing",
    "that being said", "at the end of the day",
)


def _has_bad_phrase(text: str) -> bool:
    low = " " + text.lower() + " "
    return any(f" {p} " in low for p in TITLE_BAD_PHRASES)


def _is_publishable_title(title: str) -> bool:
    """Strict validation for a title that could ship without editing."""
    if not title or not title.strip():
        return False

    title = title.strip()
    if title.endswith("...") or title.endswith(".."):
        return False

    parts = title.split()
    if len(parts) < 5 or len(parts) > 14:
        return False

    low = title.lower()
    if any(w in low.split() for w in FILLER_WORDS):
        return False
    if _looks_repetitive(title):
        return False
    if _has_bad_phrase(title):
        return False

    first = _first_word(title)
    if first in FRAGMENT_STARTS:
        return False
    if first in FORBIDDEN_STARTS:
        return False
    if first in PRONOUN_STARTS and first not in QUESTION_WORDS:
        return False

    if _last_word(title) in DANGLING_ENDINGS:
        return False

    if len(_content_words(title)) < 3:
        return False

    # A title must look like a clause, not a list of nouns.
    has_verbish = bool(re.search(
        r"\b(is|are|was|were|has|have|had|does|do|did|can|could|will|would|"
        r"should|may|might|must|makes|make|made|means|mean|shows|show|"
        r"became|becomes|turns|turned|causes|caused|reveals|revealed|"
        r"explains|explained|works|worked|matters|mattered|changed|changes|"
        r"built|build|creates|created|need|needs|needed|affect|affects|"
        r"shape|shapes|shaped|reveal|define|defines|determine|determines|"
        r"protect|protects|threaten|threatens|depend|depends|drive|drives|"
        r"remain|remains|become)\b",
        low,
    ))
    if not has_verbish and first not in QUESTION_WORDS:
        return False

    return True


def _sentence_candidates(transcript: str) -> List[str]:
    sentences = _split_sentences(transcript)
    out = []
    for raw in sentences:
        cleaned = _clean_opening(raw)
        if len(cleaned.split()) < 4:
            continue
        out.append(cleaned)
    return out


# ---------------------------------------------------------------------
# Semantic analysis
# ---------------------------------------------------------------------

def _detect_topics(text: str, max_topics: int = 3) -> List[str]:
    """Return meaningful topics from the curated lexicon, by relevance."""
    low = " " + text.lower() + " "
    counts: Counter = Counter()
    first_seen: dict = {}

    for index, (keywords, tags) in enumerate(TOPIC_RULES):
        hits = sum(low.count(k) for k in keywords)
        if hits:
            for tag in tags:
                counts[tag] += hits
                if tag not in first_seen:
                    first_seen[tag] = index

    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], first_seen.get(kv[0], 999)))
    return [tag for tag, _ in ordered[:max_topics]]


def _analyze_clip_semantics(transcript: str) -> dict:
    sentences = _sentence_candidates(transcript)
    topics = _detect_topics(transcript)

    main_idea = ""
    key_claim = ""
    best_score = -1

    for sentence in sentences:
        low = sentence.lower()
        score = 0.0
        if _has_any(low, STRONG_WORDS):
            score += 20
        if _has_any(low, EMOTIONAL_WORDS):
            score += 10
        if re.search(r"\b\d+(\.\d+)?%?\b", sentence):
            score += 10
        wc = len(sentence.split())
        if 7 <= wc <= 22:
            score += 15
        if _first_word(sentence) in QUESTION_WORDS:
            score += 8
        if _first_word(sentence) in PRONOUN_STARTS:
            score -= 15
        if _first_word(sentence) in FRAGMENT_STARTS:
            score -= 15
        if score > best_score:
            best_score = score
            main_idea = sentence

        if not key_claim and _has_any(low, STRONG_WORDS):
            key_claim = sentence

    main_idea = _strip_terminal(main_idea)
    key_claim = _strip_terminal(key_claim)

    topic = " and ".join(topics[:2]) if topics else ""

    audience = "general viewers"
    low_all = transcript.lower()
    if any(w in low_all for w in ("government", "congress", "law", "court", "policy", "copyright", "public")):
        audience = "civically engaged viewers"
    elif any(w in low_all for w in ("technology", "software", "computer", "internet", "data", "digital")):
        audience = "tech-interested viewers"
    elif any(w in low_all for w in ("money", "business", "market", "finance", "invest")):
        audience = "business-minded viewers"
    elif any(w in low_all for w in ("learn", "teach", "education", "student", "lecture")):
        audience = "curious learners"

    emotional_angle = "neutral"
    if _has_any(low_all, EMOTIONAL_WORDS):
        if any(w in low_all for w in ("love", "happy", "excited", "wonderful", "amazing")):
            emotional_angle = "positive"
        elif any(w in low_all for w in ("anger", "furious", "hate", "terrible", "horrible")):
            emotional_angle = "negative"
        else:
            emotional_angle = "engaging"

    curiosity_angle = ""
    for sentence in sentences:
        if _first_word(sentence) in QUESTION_WORDS or _has_any(sentence.lower(), CURIOSITY_WORDS):
            curiosity_angle = _strip_terminal(sentence)
            break

    return {
        "main_idea": main_idea,
        "key_claim": key_claim,
        "audience": audience,
        "topic": topic,
        "topics": topics,
        "emotional_angle": emotional_angle,
        "curiosity_angle": curiosity_angle,
    }


# ---------------------------------------------------------------------
# Title generation
# ---------------------------------------------------------------------

def _pick_variant(options: List[str], seed: str) -> str:
    """Deterministically choose one phrasing so clips differ but stay stable."""
    if not options:
        return ""
    index = sum(ord(ch) for ch in seed) % len(options)
    return options[index]


def _constructed_title(topics: List[str], content_type: str, seed: str = "") -> str:
    """Grammatical, descriptive fallback built from real topics.

    Several phrasings per content type keep titles from repeating across
    clips cut from the same longer video, while remaining grammatical and
    clearly non-clickbait.
    """
    t1 = topics[0] if topics else ""
    t2 = topics[1] if len(topics) > 1 else ""

    if t1 and t2:
        pair = f"{t1} and {t2}"
        pool = {
            "story": [
                "How {x} Changed Everything",
                "The Story Behind {x} Explained",
            ],
            "controversial": [
                "The Debate Over {x} Explained",
                "Why {x} Are Still Debated",
            ],
            "strong_opinion": [
                "A Strong Take on {x} and Why It Matters",
                "What {x} Reveal About Power",
            ],
            "surprising": [
                "What Makes {x} So Surprising",
                "What {x} Reveal About Power",
            ],
            "emotional": [
                "Why {x} Matter to Real People",
                "What {x} Reveal About Real People",
            ],
            "funny": [
                "What Makes {x} So Absurd",
                "Why {x} Are Funnier Than They Look",
            ],
            "q_and_a": [
                "What You Need to Know About {x}",
                "Why {x} Remain Hard Questions",
            ],
            "tutorial": [
                "How {x} Affect Public Life",
                "What You Need to Know About {x}",
            ],
            "news": [
                "What Is Happening With {x}",
                "Why {x} Matter Right Now",
            ],
            "motivational": [
                "Why {x} Matter More Than Ever",
                "Why {x} Are Worth Fighting For",
            ],
            "quote": [
                "What {x} Reveal About Power",
                "Why {x} Are Worth Quoting",
            ],
            "educational": [
                "{x}: Key Ideas Explained",
                "How {x} Affect Public Life",
            ],
            "insight": [
                "What {x} Reveal About Power",
                "{x}: What You Need to Know",
            ],
        }
        chosen = _pick_variant(
            pool.get(content_type, ["{x}: What You Need to Know"]), seed
        )
        return chosen.format(x=pair)

    if t1:
        pool = {
            "story": ["How {x} Changed Everything", "The Story Behind {x} Explained"],
            "controversial": ["The Debate Over {x} Explained", "Why {x} Are Still Debated"],
            "strong_opinion": ["A Strong Take on {x} and Why It Matters", "What {x} Reveal About Power"],
            "surprising": ["What Makes {x} So Surprising", "What {x} Reveal About Power"],
            "emotional": ["Why {x} Matter to Real People", "What {x} Reveal About Real People"],
            "funny": ["What Makes {x} So Absurd", "Why {x} Are Funnier Than They Look"],
            "q_and_a": ["What You Need to Know About {x}", "Why {x} Remain Hard Questions"],
            "tutorial": ["How {x} Affect Public Life", "What You Need to Know About {x}"],
            "news": ["What Is Happening With {x}", "Why {x} Matter Right Now"],
            "motivational": ["Why {x} Matter More Than Ever", "Why {x} Are Worth Fighting For"],
            "quote": ["What {x} Reveal About Power", "Why {x} Are Worth Quoting"],
            "educational": ["{x}: Key Ideas Explained", "How {x} Affect Public Life"],
            "insight": ["What {x} Reveal About Power", "{x}: What You Need to Know"],
        }
        chosen = _pick_variant(
            pool.get(content_type, ["{x}: What You Need to Know"]), seed
        )
        return chosen.format(x=t1)

    generic = {
        "story": "A Story That Is Worth Hearing",
        "controversial": "A Debate That Is Worth Following",
        "strong_opinion": "An Opinion That Is Worth Hearing",
        "surprising": "A Fact That Might Surprise You",
        "emotional": "A Moment That Is Worth Feeling",
        "funny": "A Moment That Is Worth A Laugh",
        "q_and_a": "Questions That Are Worth Answering",
        "tutorial": "An Idea That Is Worth Trying",
        "news": "A Story That Is Still Developing",
        "motivational": "An Idea That Might Motivate You",
        "quote": "A Line That Is Worth Remembering",
        "educational": "An Idea That Is Worth Understanding",
        "insight": "An Insight That Is Worth Thinking About",
    }
    return generic.get(content_type, "An Idea That Is Worth Thinking About")


def _generate_title(transcript: str, semantics: dict, max_length: int = 60) -> str:
    sentences = _sentence_candidates(transcript)
    content_type = semantics.get("_content_type", "unknown")

    scored: List[Tuple[float, str]] = []
    for sentence in sentences:
        parts = sentence.split()
        if len(parts) < 5 or len(parts) > 14:
            continue

        candidate = _strip_terminal(sentence)
        candidate = _capitalize(candidate)

        if not _is_publishable_title(candidate):
            continue
        if len(candidate) > max_length:
            continue

        low = candidate.lower()
        score = 0.0
        if _has_any(low, TITLE_STRONG):
            score += 15
        if re.search(r"\b\d+(\.\d+)?%?\b", candidate):
            score += 10
        if _first_word(candidate) in QUESTION_WORDS:
            score += 8
        wc = len(parts)
        if 6 <= wc <= 12:
            score += 8
        if _first_word(candidate) in PRONOUN_STARTS:
            score -= 20
        if _first_word(candidate) in FRAGMENT_STARTS:
            score -= 20
        if _looks_repetitive(candidate):
            score -= 30

        scored.append((score, candidate))

    # Only prefer a raw transcript sentence when it is genuinely
    # headline-worthy. Otherwise the topic template is safer.
    if scored:
        scored.sort(key=lambda item: item[0], reverse=True)
        best_score, best = scored[0]
        if best_score >= 15 and len(best) <= max_length:
            return best

    # Fall back to a constructed, grammar-safe descriptive title.
    topics = semantics.get("topics") or []
    title = _constructed_title(topics, content_type, seed=transcript[:400])
    if len(title) > max_length:
        title = _trim_at_word_boundary(title, 14)
    return title


# ---------------------------------------------------------------------
# Description, hook, hashtags, keywords
# ---------------------------------------------------------------------

def _generate_description(transcript: str, semantics: dict, max_length: int = 160) -> str:
    sentences = _sentence_candidates(transcript)
    chosen: List[str] = []

    for sentence in sentences:
        candidate = sentence.strip()
        if not candidate:
            continue
        candidate = _capitalize(candidate)
        if len(candidate.split()) < 5:
            continue
        if not candidate.endswith((".", "!", "?")):
            candidate += "."
        prospective = " ".join(chosen + [candidate])
        if len(prospective) > max_length:
            break
        chosen.append(candidate)
        if len(chosen) >= 2:
            break

    if not chosen:
        main = semantics.get("main_idea", "")
        if main:
            chosen = [_capitalize(main).rstrip(".!?") + "."]

    if not chosen:
        return "A short clip from a longer discussion."

    description = " ".join(chosen).strip()
    if not description.endswith((".", "!", "?")):
        description += "."
    if len(description) > max_length:
        description = description[:max_length].rsplit(" ", 1)[0]
        if not description.endswith((".", "!", "?")):
            description += "."
    return description


def _generate_hook(transcript: str, semantics: dict, max_length: int = 100) -> str:
    curiosity = semantics.get("curiosity_angle", "")
    if curiosity:
        hook = _capitalize(_strip_terminal(curiosity))
        if _first_word(hook) in QUESTION_WORDS:
            hook = hook.rstrip("?") + "?"
        if len(hook) <= max_length:
            return hook

    sentences = _sentence_candidates(transcript)
    best = ""
    best_score = -1.0
    for sentence in sentences:
        low = sentence.lower()
        score = 0.0
        if _first_word(sentence) in QUESTION_WORDS:
            score += 20
        if _has_any(low, STRONG_WORDS):
            score += 15
        if _has_any(low, CURIOSITY_WORDS):
            score += 15
        if _has_any(low, EMOTIONAL_WORDS):
            score += 10
        if _first_word(sentence) in PRONOUN_STARTS:
            score -= 20
        if score > best_score:
            best_score = score
            best = sentence

    if not best:
        best = semantics.get("main_idea", "") or transcript.strip()[:max_length]

    hook = _capitalize(_strip_terminal(best))
    hook = _trim_at_word_boundary(hook, 20)
    if len(hook) > max_length:
        hook = hook[:max_length].rsplit(" ", 1)[0]
    return hook


def _generate_hashtags(
    semantics: dict,
    transcript: str,
    platform: str = "youtube_shorts",
    max_hashtags: int = 5,
) -> str:
    """Hashtags from curated semantic topics, never transcript bigrams."""
    topics = list(semantics.get("topics") or [])
    content_type = semantics.get("_content_type", "unknown")

    tags: List[str] = []
    for tag in topics:
        if tag not in tags:
            tags.append(tag)
    for tag in CATEGORY_TAGS.get(content_type, CATEGORY_TAGS["unknown"]):
        if tag not in tags:
            tags.append(tag)
    for tag in FALLBACK_TAGS:
        if tag not in tags:
            tags.append(tag)

    tags = tags[: max(3, min(max_hashtags, 6))]
    return " ".join(f"#{tag}" for tag in tags)


def _generate_keywords(semantics: dict, transcript: str, max_keywords: int = 10) -> str:
    keywords: List[str] = []
    for tag in semantics.get("topics") or []:
        if tag not in keywords:
            keywords.append(tag)

    counts = Counter(_content_words(transcript))
    for word, _ in counts.most_common(30):
        if len(keywords) >= max_keywords:
            break
        if len(word) < 4:
            continue
        if word in FILLER_WORDS or word in STOP_WORDS:
            continue
        if word not in keywords:
            keywords.append(word)

    return ", ".join(keywords[:max_keywords])


# ---------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------

def generate_seo(
    transcript: str,
    max_title_length: int = 60,
    max_description_length: int = 160,
    max_hashtags: int = 5,
    platform: str = "youtube_shorts",
    content_type: Optional[str] = None,
) -> dict:
    """Generate publishable SEO metadata from a clip transcript."""
    if not transcript or not transcript.strip():
        return {
            "title": "An Idea Worth Thinking About",
            "description": "A short clip from a longer discussion.",
            "hashtags": "#Discussion #Ideas #Learning",
            "keywords": "discussion, ideas",
            "hook": "",
            "platform": platform,
            "semantics": {},
        }

    semantics = _analyze_clip_semantics(transcript)
    semantics["_content_type"] = content_type or _infer_content_type(transcript)

    title = _generate_title(transcript, semantics, max_title_length)
    description = _generate_description(transcript, semantics, max_description_length)
    hashtags = _generate_hashtags(semantics, transcript, platform, max_hashtags)
    keywords = _generate_keywords(semantics, transcript)
    hook = _generate_hook(transcript, semantics)

    # Remove the internal field before returning.
    public_semantics = {k: v for k, v in semantics.items() if not k.startswith("_")}

    logger.info(
        "SEO generated: title='%s' topics=%s type=%s platform=%s",
        title, semantics.get("topics"), semantics["_content_type"], platform,
    )

    return {
        "title": title,
        "description": description,
        "hashtags": hashtags,
        "keywords": keywords,
        "hook": hook,
        "platform": platform,
        "semantics": public_semantics,
    }


def _infer_content_type(transcript: str) -> str:
    low = transcript.lower()
    if any(w in low for w in ("joke", "funny", "hilarious", "laughter", "comedy")):
        return "funny"
    if any(w in low for w in ("debate", "disagree", "controversial", "argue")):
        return "controversial"
    if any(w in low for w in ("i remember", "once", "happened", "that day", "that night", "story")):
        return "story"
    if "?" in transcript:
        return "q_and_a"
    if any(w in low for w in ("how to", "tip", "tips", "recommend", "step by step", "guide", "try this", "avoid doing")):
        return "tutorial"
    if any(w in low for w in ("love", "hate", "fear", "amazing", "terrible", "incredible")):
        return "emotional"
    if any(w in low for w in ("because", "since", "means", "reason", "explain", "example")):
        return "educational"
    return "insight"


def generate_seo_platforms(
    transcript: str,
    max_title_length: int = 60,
    max_description_length: int = 160,
    max_hashtags: int = 5,
    content_type: Optional[str] = None,
) -> dict:
    return {
        platform: generate_seo(
            transcript,
            max_title_length,
            max_description_length,
            max_hashtags,
            platform,
            content_type,
        )
        for platform in ("youtube_shorts", "tiktok", "instagram_reels")
    }
