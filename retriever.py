"""Keyword retriever over the markdown knowledge base (no extra dependencies)."""

import logging
import re
from dataclasses import dataclass

import config

log = logging.getLogger("pawpal.retriever")

KB_DIR = config.ROOT / "knowledge_base"
STOPWORDS = {
    "a", "an", "and", "the", "to", "of", "for", "in", "on", "my", "i", "is", "it", "me", "do",
    "what", "should", "how", "can", "with", "at", "be", "am", "are", "just", "schedule", "plan",
    "need", "needs", "want", "get", "got", "new", "have", "has", "that", "this", "we", "our",
    "about", "tell", "day", "days", "time", "times", "twice", "once", "care", "takes", "take",
    "week", "weeks", "month", "months", "year", "years", "per", "or", "by", "from", "up",
}
# Map everyday words to terms that appear in the knowledge base.
ALIASES = {
    "puppies": "puppy", "pup": "puppy", "kitten": "cat", "kittens": "cat", "kitty": "cat",
    "bunny": "rabbit", "bunnies": "rabbit", "old": "senior", "elderly": "senior", "aging": "senior",
    "pill": "medication", "pills": "medication", "meds": "medication", "med": "medication",
    "medicine": "medication", "dogs": "dog", "cats": "cat", "rabbits": "rabbit",
    "guinea": "guinea", "pig": "pig", "hamsters": "hamster", "gerbils": "gerbil",
}


@dataclass
class Snippet:
    """One retrievable section of the knowledge base."""

    source_id: str  # e.g. "dog_puppy#Feeding"
    title: str
    text: str
    score: float = 0.0


def tokenize(text: str) -> list[str]:
    """Lowercase, split into words, drop stopwords, and apply aliases."""
    words = re.findall(r"[a-z]+", text.lower())
    return [ALIASES.get(w, w) for w in words if w not in STOPWORDS and len(w) > 1]


def load_snippets() -> list[Snippet]:
    """Split every knowledge-base file into one snippet per '## ' section."""
    snippets: list[Snippet] = []
    for path in sorted(KB_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        title = raw.splitlines()[0].lstrip("# ").strip()
        for section in re.split(r"^## ", raw, flags=re.MULTILINE)[1:]:
            heading, _, body = section.partition("\n")
            snippets.append(
                Snippet(f"{path.stem}#{heading.strip()}", title, f"{heading.strip()}: {body.strip()}")
            )
    return snippets


def retrieve(query: str, k: int = 4, min_score: float = 2.0) -> list[Snippet]:
    """Return up to k snippets ranked by keyword overlap with the query.

    A match in the file title (species, life stage) counts double, so "puppy"
    prefers puppy notes. Snippets scoring below min_score are dropped, so an
    off-topic query returns an empty list instead of weak guesses.
    """
    query_terms = set(tokenize(query))
    results: list[Snippet] = []
    for snip in load_snippets():
        title_terms = set(tokenize(snip.title))
        body_terms = set(tokenize(snip.text))
        score = 2.0 * len(query_terms & title_terms) + len(query_terms & body_terms)
        if score >= min_score:
            results.append(Snippet(snip.source_id, snip.title, snip.text, score))
    results.sort(key=lambda s: s.score, reverse=True)
    top = results[:k]
    log.info("query=%r terms=%s hits=%s", query, sorted(query_terms), [s.source_id for s in top])
    return top
