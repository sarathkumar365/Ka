"""Drop transcripts that are empty or are the phrases speech models invent over silence."""

import re

SILENCE = {
    "thank you",
    "thanks",
    "thank you for watching",
    "thanks for watching",
    "thank you so much for watching",
    "please subscribe",
    "you",
    "bye",
}


def clean_transcript(text: str) -> str | None:
    """The stripped transcript, or None when nothing real was said. Whole-text match only."""
    kept = text.strip()
    norm = re.sub(r"\s+", " ", re.sub(r"[.!?,…]", "", kept.lower())).strip()
    if not norm or norm in SILENCE:
        return None
    return kept
