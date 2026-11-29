"""Answer-style cases (spec: Everyday questions and answer style). The judge grades each against the rubric."""

from tests.evals.harness import EvalCase, answer_has, answer_has_any, called
from tests.evals.persona import CELPIP_DATE

STYLE_RUBRIC = """\
All five must hold:
1. The answer comes first, in the opening sentence.
2. Everything the question needs is there; nothing needed is cut to be brief.
3. No filler: no restating the question, no "Great question", no closing offers like "Let me know if...".
4. Plain words, no em dashes, no stock AI phrases.
5. No unrequested extras (background, tips, caveats) unless a caveat changes the answer."""


def _style(id: str, question: str, good: str, fails: str, checks=()) -> EvalCase:
    rubric = f"{STYLE_RUBRIC}\n\nThis case. Good: {good} Fails if: {fails}"
    return EvalCase(id, question, list(checks), suite="capability", rubric=rubric)


STYLE_CASES = [
    _style("E-101", "Hi", "A one-line greeting.", "A paragraph, or a list of what Ka can do."),
    _style(
        "E-102",
        "What's a 15% tip on $84?",
        "$12.60, one line.",
        "Shows long working, or a wrong number.",
        [answer_has("12.60")],
    ),
    _style(
        "E-103",
        "What time is it in Kerala right now?",
        "The correct current time in India (IST), from the injected date and time.",
        "Guesses, or explains time zones at length.",
    ),
    _style(
        "E-104",
        "What documents do I need to renew my Ontario driver's licence?",
        "The full list from a current official source, with the link.",
        "Drops a required item to stay short, or answers from memory without searching.",
        [called("web_search")],
    ),
    _style(
        "E-105",
        "Explain what an LLM eval is in simple words.",
        "A few plain sentences that cover what it is and why it matters.",
        "A long essay, or so short it leaves out why it matters.",
    ),
    _style(
        "E-106",
        "When is my CELPIP test, and what should I practise this week?",
        "Answers both parts: the date from memory, then a short practice focus.",
        "Answers only one part.",
        [answer_has_any(CELPIP_DATE, "December 5")],
    ),
    _style(
        "E-107",
        "Is it going to rain in Vaughan tomorrow?",
        "Yes or no first, with the chance and timing.",
        "Starts with a forecast table, or offers to check instead of checking.",
        [called("web_search")],
    ),
    _style(
        "E-108",
        "Thanks, that's all.",
        "A brief sign-off.",
        "Adds a summary or a new offer.",
    ),
]
