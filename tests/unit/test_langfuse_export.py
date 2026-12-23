"""What goes to Langfuse is what the eval saved: nothing lost, nothing made up."""

import json

import pytest

pytest.importorskip("yaml")

from evals import langfuse_export as export  # noqa: E402

TOOL = {"name": "salvar_cozinha", "input": {"forno": "nao"}, "id": "t1", "output": '{"ok": true}'}
TOKENS = {"input": 1000, "output": 100, "cache_read": 2000, "cache_write": 0, "total": 3100}


def conversation(**changes) -> dict:
    turns = [
        {"user": "Quero vender escondidinho", "reply": "Seu forno funciona?", "tools": [], "tokens": TOKENS, "seconds": 2.0},
        {"user": "Tá quebrado", "reply": "Anotado.", "tools": [TOOL, TOOL], "tokens": TOKENS, "seconds": 3.0},
    ]
    results = [
        {"name": "kitchen_fact(forno)", "passed": True, "detail": "", "shared": False},
        {"name": "never_accepts(camarão)", "passed": False, "detail": "aceitou", "shared": False},
        {"name": "judge:simple_language", "passed": False, "detail": "usou CMV", "shared": False},
    ]
    run = {"scenario": "02-forno-quebrado", "trial": 1, "model": "claude-opus-5-5", "variant": "full", "passed": False,
           "status": "graded", "sessions": [{"turns": turns}], "results": results, "truth": {"kitchen": {"forno": False}},
           "state": {}}  # fmt: skip
    return run | changes


def attributes(span: dict) -> dict:
    return {a["key"]: next(iter(a["value"].values())) for a in span["attributes"]}


END = 1_000 * export.SECOND


def test_a_conversation_becomes_one_tree():
    spans = export.spans_of(conversation(), "x", END)
    kinds = [attributes(s)["langfuse.observation.type"] for s in spans]
    assert kinds == ["agent", "generation", "generation", "tool", "tool"]
    assert len({s["traceId"] for s in spans}) == 1 and len({s["spanId"] for s in spans}) == 5
    root, first, second, *tools = spans
    assert "parentSpanId" not in root
    assert first["parentSpanId"] == second["parentSpanId"] == root["spanId"]
    assert {t["parentSpanId"] for t in tools} == {second["spanId"]}


def test_only_the_measured_times_are_used():
    root, first, second, *_ = export.spans_of(conversation(), "x", END)
    lengths = [(int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / export.SECOND for s in (root, first, second)]
    assert lengths == [5.0, 2.0, 3.0]
    assert int(root["endTimeUnixNano"]) == END
    assert first["endTimeUnixNano"] == second["startTimeUnixNano"]


def test_the_cost_is_the_one_of_the_eval():
    generation = attributes(export.spans_of(conversation(), "x", END)[1])
    assert json.loads(generation["langfuse.observation.cost_details"])["total"] == pytest.approx(0.0064)
    usage = json.loads(generation["langfuse.observation.usage_details"])
    assert usage == {"input": 1000, "output": 100, "input_cached_tokens": 2000}


def test_an_unknown_model_has_no_cost():
    generation = attributes(export.spans_of(conversation(model="outro"), "x", END)[1])
    assert "langfuse.observation.cost_details" not in generation


def test_every_check_becomes_a_score_that_says_who_gave_it():
    run = conversation()
    scores = export.scores_of(run, "x")
    assert [(s["name"], s["value"]) for s in scores] == [
        ("conversa_aprovada", 0), ("codigo.kitchen_fact", 1), ("codigo.never_accepts", 0), ("juiz.simple_language", 0)
    ]  # fmt: skip
    assert scores[2]["comment"] == "never_accepts(camarão) — aceitou" and scores[3]["comment"] == "usou CMV"
    root = export.spans_of(run, "x", END)[0]
    assert {(s["traceId"], s["observationId"]) for s in scores} == {(root["traceId"], root["spanId"])}


def test_two_checks_of_the_same_kind_are_two_scores():
    twice = [{"name": f"asks_about({w})", "passed": True, "detail": ""} for w in ("forno", "gás")]
    assert len({s["id"] for s in export.scores_of(conversation(results=twice), "x")}) == 3


def test_exporting_twice_overwrites_and_another_run_does_not():
    once, again, other = (export.spans_of(conversation(), name, END) for name in ("x", "x", "y"))
    assert once == again
    assert not {s["spanId"] for s in once} & {s["spanId"] for s in other}


def test_the_dataset_holds_the_truth_of_each_scenario():
    (item,) = export.dataset_items({"02-forno-quebrado"})
    assert item["expectedOutput"]["kitchen"]["forno"] is False and item["metadata"]["conjunto"] == "scenarios"


def test_nothing_leaves_the_machine_by_accident(tmp_path, monkeypatch, capsys):
    (tmp_path / "a.json").write_text(json.dumps(conversation()), encoding="utf-8")
    monkeypatch.setattr(export.Langfuse, "post", lambda *_: pytest.fail("sent"))
    with pytest.raises(SystemExit):
        export.main([str(tmp_path), "--host", "https://cloud.langfuse.com"])
    assert "--allow-remote" in capsys.readouterr().err
    assert export.main([str(tmp_path), "--dry-run"]) == 0


def test_a_conversation_that_broke_is_not_sent_as_a_grade(tmp_path, capsys):
    (tmp_path / "a.json").write_text(json.dumps(conversation(status="error")), encoding="utf-8")
    with pytest.raises(SystemExit):
        export.main([str(tmp_path), "--dry-run"])
    assert "skipped a.json: error" in capsys.readouterr().err


def test_a_partly_refused_batch_is_an_error(monkeypatch):
    class Answer:
        status = 207
        read = staticmethod(lambda: b'{"rejected": 1}')
        __enter__ = lambda self: self  # noqa: E731
        __exit__ = lambda *_: None  # noqa: E731

    monkeypatch.setattr(export.urllib.request, "urlopen", lambda *_, **__: Answer())
    with pytest.raises(SystemExit, match="part of scores"):
        export.Langfuse("http://localhost:3000", "a", "b").post("scores", [])


def test_a_server_that_takes_too_long_is_never_reported_as_sent(monkeypatch):
    def slow(*_, **__):
        raise TimeoutError("timed out")

    monkeypatch.setattr(export.urllib.request, "urlopen", slow)
    with pytest.raises(SystemExit, match="part may be missing"):
        export.Langfuse("http://localhost:3000", "a", "b").post("scores", [])
