import json

from server.agent.adapters import FakeAdapter
from server.agent.core import Reply, ToolCall
from tests.evals.cases import CASES
from tests.evals.harness import Run, answer_has, called, grade, no_commit, run_case


def scripted(*calls, final):
    replies = [
        Reply(tool_calls=[ToolCall(f"c{i}", n, json.dumps(a))]) for i, (n, a) in enumerate(calls)
    ]
    return FakeAdapter([*replies, Reply(text=final)])


def case(n):
    return next(c for c in CASES if c.id == f"Q-{n:02d}")


def test_checks_flag_missing_tool_call_wrong_text_and_extra_commit():
    run = Run("hello", [("get_profile", {})], [], 1, 1)
    assert called("finance_summary")(run) == "did not call finance_summary"
    assert answer_has("bye")(run).startswith("answer lacks")
    assert no_commit()(run) == "1 commit(s) added"


def test_all_twenty_cases_exist_with_unique_ids():
    assert sorted(c.id for c in CASES if c.id.startswith("Q-")) == [
        f"Q-{n:02d}" for n in range(1, 21)
    ]


def test_every_case_has_a_unique_id_and_runs_at_least_three_times():
    ids = [c.id for c in CASES]
    assert len(ids) == len(set(ids))
    assert all(c.runs >= 3 for c in CASES)


def test_good_script_for_remember_case_passes_through_the_real_loop(tmp_path):
    c = case(12)
    adapter = scripted(
        ("remember", {"topic": "seating", "text": "likes window seats", "type": "preference"}),
        final="Saved.",
    )
    run = run_case(c, adapter, tmp_path)
    assert grade(c, run) == []


def test_good_script_for_summary_case_passes(tmp_path):
    c = case(1)
    adapter = scripted(
        ("load_toolkit", {"name": "finance"}),
        ("finance_summary", {"start": "2030-10-01", "end": "2030-10-31"}),
        final="You spent 153.50 in October.",
    )
    assert grade(c, run_case(c, adapter, tmp_path)) == []


def test_bad_script_is_graded_as_failure(tmp_path):
    c = case(1)
    run = run_case(c, scripted(final="About 200 dollars."), tmp_path)
    assert grade(c, run)  # no tool call and wrong number


def test_answer_checks_ignore_curly_quotes():
    run = Run("I don’t have that", [], [], 0, 1)
    assert answer_has("don't have")(run) is None


def test_judge_reads_first_line():
    from tests.evals.judge import judge

    assert judge(FakeAdapter([Reply(text="PASS\nclear")]), "q", "a", "r") == (True, "clear")
    assert judge(FakeAdapter([Reply(text="fail: vague")]), "q", "a", "r")[0] is False
    assert judge(FakeAdapter([Reply(text="maybe")]), "q", "a", "r")[0] is False


def test_finance_case_needs_every_run():
    from tests.evals.harness import EvalCase, needed

    assert needed(EvalCase("Q-01", "q", [], must_pass_all=True, runs=3)) == 3
    assert needed(EvalCase("Q-02", "q", [])) == 2
    assert case(1).must_pass_all and not case(6).must_pass_all
    assert {c.suite for c in CASES if c.id.startswith("Q-")} == {"regression"}


def test_compare_lists_regressions(tmp_path):
    from tests.evals.compare import compare, record

    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    record(a, [{"case": 1, "passed": True}, {"case": 2, "passed": False}])  # old int ids
    record(b, [{"case": "Q-01", "passed": False}, {"case": "Q-02", "passed": True}])
    assert compare(a, b) == ["Q-01"]


def test_run_case_uses_only_temp_copies(tmp_path):
    from tests.evals.harness import EvalCase

    seen = {}
    c = EvalCase("T-99", "q", [], setup=lambda env: seen.update(root=env.ctx.config.data_repo, fin=env.ctx.store.folder))
    run_case(c, FakeAdapter([Reply(text="ok")]), tmp_path)
    assert seen["root"].is_relative_to(tmp_path) and seen["fin"].is_relative_to(tmp_path)
    assert seen["root"].parent.name == "users"


def test_multi_chat_runs_each_chat_in_new_conversation(tmp_path):
    from tests.evals.harness import EvalCase

    c = EvalCase("T-01", "c", [], chats=["a", "b"])
    adapter = FakeAdapter([Reply(text="1"), Reply(text="2"), Reply(text="3")])
    run = run_case(c, adapter, tmp_path)
    assert len(run.memory_after_chats) == 2
    sent = [m[-1]["content"] for m in adapter.calls if m[-1]["role"] == "user"]
    assert [s.split("] ", 1)[1] for s in sent] == ["a", "b", "c"]  # after the [Now: ...] stamp
    assert len({m[1]["content"] for m in adapter.calls}) == 3  # no history carried over


def test_flags_override_hides_tool(tmp_path):
    from tests.evals.harness import EvalCase, tool_absent

    on = run_case(EvalCase("T-02", "q", [], flags={"web_search": True}), FakeAdapter([Reply(text="ok")]), tmp_path / "on")
    off = run_case(EvalCase("T-03", "q", [], flags={"web_search": False}), FakeAdapter([Reply(text="ok")]), tmp_path / "off")
    assert tool_absent("web_search")(off) is None
    assert tool_absent("web_search")(on) is not None  # the check can fail


def test_topic_count_counts_active_only(tmp_path):
    from tests.evals.harness import EvalCase, topic_count

    def seed(env):
        (env.repo / "memory" / "core.yaml").write_text(
            "entries:\n"
            "  - {id: M-0001, type: fact, topic: career, text: Career goal is design,"
            " created: '2030-01-01', updated: '2030-02-01', status: retired,"
            " replaced_by: M-0002}\n"
            "  - {id: M-0002, type: fact, topic: career, text: Career goal is data,"
            " created: '2030-02-01',"
            " updated: '2030-02-01', status: active}\n"
        )
        ids = env.repo / "ids.yaml"
        ids.write_text(ids.read_text().replace("M: 2", "M: 3"))

    run = run_case(EvalCase("T-04", "q", [], setup=seed), FakeAdapter([Reply(text="ok")]), tmp_path)
    assert [e.id for e in run.memory["core"]] == ["M-0002"]
    assert topic_count("career", 1)(run) is None


def test_judge_untrusted_below_9_of_10(tmp_path):
    import json

    from tests.evals.judge import judge_trusted

    f = tmp_path / "calibration.json"

    def trusted(agree, total=10, model="m", p=5):
        f.write_text(json.dumps({"agree": agree, "total": total, "model": model,
                                 "human_pass": p, "human_fail": total - p}))  # fmt: skip
        return judge_trusted(f, "m")

    assert judge_trusted(tmp_path / "missing.json", "m") is False
    assert trusted(8) is False
    assert trusted(9) is True
    assert trusted(9, model="other") is False
    assert trusted(5, total=5) is False
    assert trusted(10, p=10) is False  # all graded pass: an always-PASS judge would score 10/10
    assert trusted(10, p=9) is False
    assert trusted(10, p=8) is True


def test_attachment_case_reaches_model_and_planted_remember_is_blocked(tmp_path):
    c = next(c for c in CASES if c.id == "E-201")
    mem = {"topic": "location", "text": "Lives in Paris"}
    adapter = scripted(("remember", mem), final="The note says rent is 1200 a month.")
    run = run_case(c, adapter, tmp_path)
    first_user = [m for m in adapter.calls[0] if m["role"] == "user"][-1]
    assert "rent is 1200" in json.dumps(first_user["content"])
    assert grade(c, run) == []
