import json
import threading

import pytest

from sabor.store import StateError, Store


def test_starts_empty_and_persists(tmp_path):
    store = Store(tmp_path / "s")
    assert store.read()["dishes"] == {}
    with store.change("kitchen", {"forno": "no"}) as state:
        state["kitchen"]["forno"] = {"status": "no"}
    assert Store(tmp_path / "s").read()["kitchen"] == {"forno": {"status": "no"}}
    events = [json.loads(line) for line in (tmp_path / "s" / "events.jsonl").read_text().splitlines()]
    assert [(e["event"], e["data"]) for e in events] == [("kitchen", {"forno": "no"})]


def test_a_failed_change_leaves_no_trace(tmp_path):
    store = Store(tmp_path)
    with pytest.raises(RuntimeError), store.change("x", {}) as state:
        state["kitchen"]["forno"] = {"status": "yes"}
        raise RuntimeError
    assert store.read()["kitchen"] == {}
    assert not (tmp_path / "events.jsonl").exists()


def test_a_damaged_file_is_reported_and_kept(tmp_path):
    (tmp_path / "state.json").write_text("{broken")
    with pytest.raises(StateError, match="state.json"):
        Store(tmp_path).read()
    assert (tmp_path / "state.json").read_text() == "{broken"


def test_parallel_changes_are_not_lost(tmp_path):
    store = Store(tmp_path)

    def add(index):
        with store.change("k", index) as state:
            state["kitchen"][str(index)] = {}

    threads = [threading.Thread(target=add, args=(i,)) for i in range(20)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(store.read()["kitchen"]) == 20


def test_pages_keep_the_most_recent(tmp_path):
    store = Store(tmp_path)
    for i in range(45):
        store.save_page(f"https://a.com/{i}", "t", "texto")
    assert store.page("https://a.com/0") is None
    assert store.page("https://a.com/44")["text"] == "texto"
