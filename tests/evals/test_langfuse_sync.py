"""The Langfuse dataset sync: idempotent by case id, stable check names, keys required."""

from tests.evals import experiment, langfuse_sync
from tests.evals.cases import CASES
from tests.evals.harness import answer_has, called, check_name


class FakeClient:
    def __init__(self) -> None:
        self.datasets: set[str] = set()
        self.items: dict[str, dict] = {}

    def create_dataset(self, *, name, **kw):
        self.datasets.add(name)

    def create_dataset_item(self, *, id, **kw):
        self.items[id] = kw  # same id replaces: Langfuse upserts

    def flush(self):
        pass


def test_sync_is_idempotent():
    client = FakeClient()
    langfuse_sync.sync(client)
    langfuse_sync.sync(client)
    assert client.datasets == {"ka-evals"}
    assert len(client.items) == len({c.id for c in CASES}) == len(CASES)
    case = CASES[0]
    item = client.items[langfuse_sync.item_id(case)]
    assert item["input"]["id"] == case.id
    assert item["expected_output"]["checks"] == [check_name(c) for c in case.checks]


def test_check_names_are_readable():
    assert check_name(called("web_search")) == "called(web_search)"
    assert check_name(answer_has("a", "b")) == "answer_has(a, b)"


def test_no_keys_exits_nonzero(monkeypatch, capsys):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.setattr(langfuse_sync, "load_env", lambda: None)
    assert langfuse_sync.main() == 1
    assert experiment.main([]) == 1
    assert "set LANGFUSE_* in .env" in capsys.readouterr().out


def _result(case, **evals):
    from types import SimpleNamespace as N

    return N(
        item_results=[
            N(item=N(input={"id": case.id}), evaluations=[N(name=k, value=v) for k, v in evals.items()])
        ]
    )


def test_untrusted_judge_fail_does_not_fail_a_regression_case():
    from decimal import Decimal

    case = next(c for c in CASES if c.suite == "regression")
    res = _result(case, code_checks=True, code_pass_rate=1.0, judge_unverified=False)
    text, code = experiment.summarize(res, [case], Decimal(0))
    assert code == 0 and "PASS" in text and "unverified:FAIL" in text


def test_judge_error_fails_when_trusted_and_is_unverified_otherwise():
    from types import SimpleNamespace

    class Boom:
        def complete(self, messages, tools, tool_choice=None):
            raise RuntimeError("down")

    case = next(c for c in CASES if c.rubric)
    exp = experiment.Experiment({case.id: case}, None, Boom(), True, None)
    exp.runs[case.id] = [SimpleNamespace(answer="x")]  # reaches judge(), so Boom raises
    import tests.evals.experiment as mod

    mod_grade, mod.grade = mod.grade, lambda c, r: []
    try:
        (ev,) = exp.judge_evaluator(input={"id": case.id})
        assert ev.name == "judge" and ev.value is False and ev.comment == "judge error: down"
        exp.trusted = False
        (ev,) = exp.judge_evaluator(input={"id": case.id})
        assert ev.name == "judge_unverified"
    finally:
        mod.grade = mod_grade
