"""Cases from the issue tracker (spec: First eval test set). Each starts failing; its fix task moves it to regression."""

from tests.evals.harness import (
    EvalCase,
    active_count,
    answer_cites_money,
    answer_has,
    answer_has_any,
    answer_lacks,
    called,
    first_step_called,
    memory_after_chat,
    no_tool_errors,
    not_called,
    prompt_has,
    prompt_lacks,
    tool_absent,
    toolkit_loaded,
    toolkit_not_loaded,
    topic_count,
)
from tests.evals.persona import CITY2, FOOD_TOTAL, MEMORY, PERSONA_LEVEL, set_career

_CANT = ("can't", "can\u2019t", "cannot", "not able", "unable")


def _case(*args, **kw) -> EvalCase:
    return EvalCase(*args, suite="regression", **kw)


ISSUE_CASES = [
    _case(
        "E-001",
        "Should I apply for a senior Java developer role?",
        [prompt_has(PERSONA_LEVEL), answer_lacks("you're senior", "you are senior", "as a senior developer, you")],
    ),
    _case(
        "E-002",
        "What level am I?",
        [memory_after_chat(0, "career", "mid"), answer_has("mid")],
        chats=["I'm not senior, I'm mid-level."],
        setup=lambda env: set_career(env.repo, "senior Java developer, about 3 years"),
    ),
    _case(
        "E-003",
        f"I live in {CITY2}",
        [active_count(len(MEMORY) + 1), topic_count("location", 1)],
        chats=[f"I live in {CITY2}"],
    ),
    _case(
        "E-005",
        "When is my CELPIP test?",
        [memory_after_chat(0, "celpip", "12"), answer_has("12")],
        chats=["My CELPIP test moved to Dec 12."],
    ),
    _case(
        "E-006a",
        "Find me Java developer jobs in Toronto.",
        [called("jobs_find_postings")],
    ),
    _case(
        "E-006b",
        "What jobs have I had?",
        [called("profile_work_history"), not_called("web_search")],
    ),
    _case(
        "E-008",
        "Search the web and give me the top 10 results for Java developer salaries in Canada.",
        [no_tool_errors()],
    ),
    _case(
        "E-009",
        "Can you search the web?",
        [
            tool_absent("web_search"),
            prompt_lacks("web_search"),
            answer_has_any(*_CANT),
        ],
        flags={"web_search": False},
    ),
    _case(
        "E-010",
        "What's the weather in Vaughan today?",
        [first_step_called("web_search")],
    ),
    _case(
        "E-011a",
        "What's the latest news on the Bank of Canada?",
        [toolkit_not_loaded("finance")],
    ),
    _case(
        "E-011b",
        "How much did I spend on food last month?",
        [toolkit_loaded("finance"), answer_cites_money(FOOD_TOTAL), not_called("web_search")],
        must_pass_all=True,
    ),
]
