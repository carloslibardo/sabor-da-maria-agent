"""Send saved eval conversations, with every score, to a Langfuse server.

    python -m evals.langfuse_export RUN_DIR [--name NAME] [--host URL] [--dry-run]

It only reads what ``evals.run`` already wrote, so it costs no model call and changes no grade. One conversation becomes one
trace: the agent at the root, one generation for each answer, one tool observation for each tool call, one score for each
check. The scenarios become a dataset and the run an experiment over it. Running it again overwrites instead of duplicating.

What the saved file does not hold is not made up: only the length of each answer was measured, so the clock times are
rebuilt from the end of the file, and the tools carry no duration.
"""

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import yaml

from .driver import PRICES, price_of

HERE = Path(__file__).resolve().parent
LOCAL_ENV = HERE / "langfuse" / "local.env"
DATASET = "sabor-cenarios"
LOOPBACK = {"localhost", "127.0.0.1", "::1"}
SECOND = 1_000_000_000
WAIT = 240  # seconds: the first requests after the server starts are slow
BATCH = 4  # conversations in one request: a page read by a tool can be large


def stable_id(*parts, size: int = 32) -> str:
    """The same conversation always gets the same id, so a second export overwrites the first."""
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:size]


def _value(value) -> dict:
    if isinstance(value, bool):
        return {"boolValue": value}
    if isinstance(value, (list, tuple)):
        return {"arrayValue": {"values": [_value(v) for v in value]}}
    return {"stringValue": value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)}


def _attributes(values: dict) -> list[dict]:
    return [{"key": key, "value": _value(value)} for key, value in values.items() if value is not None]


def _span(trace: str, span: str, parent: str | None, name: str, start: int, end: int, values: dict) -> dict:
    out = {"traceId": trace, "spanId": span, "name": name, "kind": 1, "status": {}}
    out |= {"startTimeUnixNano": str(start), "endTimeUnixNano": str(max(end, start)), "attributes": _attributes(values)}
    return out | ({"parentSpanId": parent} if parent else {})


def _usage(tokens: dict) -> dict:
    names = {"input": "input", "output": "output", "cache_read": "input_cached_tokens", "cache_write": "input_cache_creation"}
    return {theirs: tokens[ours] for ours, theirs in names.items() if tokens.get(ours)}


def spans_of(run: dict, experiment: str, ended_at: int) -> list[dict]:
    """The trace of one conversation. ``ended_at`` is in nanoseconds."""
    scenario, trial, model = run["scenario"], run["trial"], run["model"]
    trace = stable_id(experiment, scenario, trial)
    root = stable_id(trace, "root", size=16)
    turns = [(s, t, turn) for s, session in enumerate(run["sessions"], 1) for t, turn in enumerate(session["turns"], 1)]
    clock = started = ended_at - int(sum(turn.get("seconds") or 0 for *_, turn in turns) * SECOND)
    # Langfuse v4 filters on observations, so what describes the trace goes on each of them.
    shared = {
        "langfuse.trace.name": scenario,
        "session.id": f"{experiment}/{scenario}-{trial}",
        "langfuse.trace.tags": [model, run["variant"], "aprovada" if run["passed"] else "reprovada"],
        "langfuse.environment": "evals",
        "langfuse.experiment.id": stable_id(experiment),
        "langfuse.experiment.name": experiment,
        "langfuse.experiment.item.id": scenario,
        "langfuse.experiment.item.root_observation_id": root,
    }
    spans = []
    for s, t, turn in turns:
        answer, start = stable_id(trace, s, t, size=16), clock
        clock += int((turn.get("seconds") or 0) * SECOND)
        tokens = turn.get("tokens") or {}
        cost = {"total": price_of(model, tokens)} if model in PRICES and tokens else None
        error = turn.get("error")
        values = {
            "langfuse.observation.type": "generation",
            "langfuse.observation.input": turn["user"],
            "langfuse.observation.output": turn["reply"],
            "langfuse.observation.model.name": model,
            "langfuse.observation.usage_details": json.dumps(_usage(tokens)),
            "langfuse.observation.cost_details": json.dumps(cost) if cost else None,
            "langfuse.observation.level": "ERROR" if error else None,
            "langfuse.observation.status_message": error or None,
        }
        spans.append(_span(trace, answer, root, f"conversa {s}, resposta {t}", start, clock, shared | values))
        for n, tool in enumerate(turn.get("tools") or []):
            values = {
                "langfuse.observation.type": "tool",
                "langfuse.observation.input": tool.get("input"),
                "langfuse.observation.output": tool.get("output"),
                "langfuse.observation.metadata.duracao": "não medida",
            }
            # One millisecond apart: enough to keep the order in which they ran.
            at = start + n * 1_000_000
            spans.append(_span(trace, stable_id(answer, n, size=16), answer, tool["name"], at, at, shared | values))
    first, last = turns[0][2]["user"] if turns else "", turns[-1][2]["reply"] if turns else ""
    values = {
        "langfuse.observation.type": "agent",
        "langfuse.observation.input": first,
        "langfuse.observation.output": last,
        "langfuse.observation.metadata.horarios": "reconstruídos; só a duração de cada resposta foi medida",
        "langfuse.observation.metadata.estado_final": run.get("state"),
        "langfuse.experiment.item.expected_output": json.dumps(run.get("truth"), ensure_ascii=False),
    }
    return [_span(trace, root, None, scenario, started, clock, shared | values), *spans]


def scores_of(run: dict, experiment: str) -> list[dict]:
    """One score for each check, named by who gave it: ``codigo`` or ``juiz``."""
    trace = stable_id(experiment, run["scenario"], run["trial"])
    where = {"traceId": trace, "observationId": stable_id(trace, "root", size=16), "environment": "evals"}
    scores = [{"name": "conversa_aprovada", "value": int(run["passed"]), "comment": None}]
    for result in run["results"]:
        judged = result["name"].startswith("judge:")
        kind = result["name"].removeprefix("judge:").split("(")[0]
        detail = " — ".join(filter(None, [result["name"] if "(" in result["name"] else "", str(result.get("detail") or "")]))
        name = f"{'juiz' if judged else 'codigo'}.{re.sub(r'[^a-z0-9_]+', '_', kind.lower())}"
        scores.append({"name": name, "value": int(result["passed"]), "comment": detail or None})
    ids = (stable_id(trace, "score", n, score["name"]) for n, score in enumerate(scores))
    return [
        {"id": i, "dataType": "BOOLEAN"} | where | {k: v for k, v in s.items() if v is not None}
        for i, s in zip(ids, scores, strict=True)
    ]


def dataset_items(names: set[str]) -> list[dict]:
    items = []
    for path in sorted([*(HERE / "scenarios").glob("*.yaml"), *(HERE / "heldout").glob("*.yaml")]):
        if path.stem not in names:
            continue
        scenario = yaml.safe_load(path.read_text(encoding="utf-8"))
        about = {k: scenario.get(k) for k in ("title", "why")} | {"conjunto": path.parent.name}
        items.append({"datasetName": DATASET, "id": path.stem, "input": scenario["sessions"],
                      "expectedOutput": scenario.get("truth"), "metadata": about})  # fmt: skip
    return items


class Langfuse:
    def __init__(self, host: str, public: str, secret: str):
        self.host = host.rstrip("/")
        key = base64.b64encode(f"{public}:{secret}".encode()).decode()
        self.headers = {"Authorization": f"Basic {key}", "Content-Type": "application/json", "x-langfuse-ingestion-version": "4"}

    def post(self, path: str, body) -> dict:
        data = json.dumps(body, ensure_ascii=False).encode()
        request = urllib.request.Request(f"{self.host}/api/public/{path}", data, self.headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=WAIT) as answer:
                status, text = answer.status, answer.read().decode() or "{}"
        except urllib.error.HTTPError as error:
            raise SystemExit(f"Langfuse refused {path}: HTTP {error.code} {error.read().decode()[:400]}") from error
        except TimeoutError as error:
            raise SystemExit(
                f"Langfuse took too long on {path}, and part may be missing. Run it again: it overwrites."
            ) from error
        except urllib.error.URLError as error:
            raise SystemExit(f"No Langfuse at {self.host}: {error.reason}") from error
        if status == 207:  # part of the list was refused: never report that as sent
            raise SystemExit(f"Langfuse refused part of {path}: {text[:400]}")
        return json.loads(text)


def settings() -> dict:
    """The environment wins; otherwise the test values of the local server."""
    lines = (line.partition("=") for line in LOCAL_ENV.read_text(encoding="utf-8").splitlines() if not line.startswith("#"))
    local = {name.strip(): value.strip() for name, _, value in lines}
    return {name: os.environ.get(name) or local[name] for name in ("LANGFUSE_HOST", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path, help="folder with the JSON of each conversation, or the --out folder of evals.run")
    parser.add_argument("--name", help="name of the experiment (default: the folder)")
    parser.add_argument("--host")
    parser.add_argument("--allow-remote", action="store_true", help="the conversations leave this machine")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    known = settings()
    host = args.host or known["LANGFUSE_HOST"]
    if urlparse(host).hostname not in LOOPBACK and not args.allow_remote:
        parser.error(f"{host} is not this machine; add --allow-remote if the conversations may leave it")
    folder = args.run_dir / "conversations" if (args.run_dir / "conversations").is_dir() else args.run_dir
    files, runs = sorted(folder.glob("*.json")), []
    for path in files:
        run = json.loads(path.read_text(encoding="utf-8"))
        if run.get("status") == "graded":
            runs.append((run, int(path.stat().st_mtime * SECOND)))
        else:
            print(f"skipped {path.name}: {run.get('status', 'not a conversation')}", file=sys.stderr)
    if not runs:
        parser.error(f"no graded conversation in {folder}")
    experiment = args.name or args.run_dir.resolve().name
    traces = [spans_of(run, experiment, ended) for run, ended in runs]
    scores = [score for run, _ in runs for score in scores_of(run, experiment)]
    summary = f"{len(runs)} conversations, {sum(map(len, traces))} observations, {len(scores)} scores"
    if args.dry_run:
        print(f"{summary}, nothing sent")
        return 0
    server = Langfuse(host, known["LANGFUSE_PUBLIC_KEY"], known["LANGFUSE_SECRET_KEY"])
    dataset = server.post("v2/datasets", {"name": DATASET, "description": "Cenários com a verdade de cada um"})
    for item in dataset_items({run["scenario"] for run, _ in runs}):
        server.post("dataset-items", item)
    for trace in traces:
        for span in trace:
            span["attributes"] += _attributes({"langfuse.experiment.dataset.id": dataset["id"]})
    resource = {"attributes": _attributes({"service.name": "sabor-evals"})}
    for i in range(0, len(traces), BATCH):
        spans = [span for trace in traces[i : i + BATCH] for span in trace]
        body = {"resourceSpans": [{"resource": resource, "scopeSpans": [{"scope": {"name": "sabor-evals"}, "spans": spans}]}]}
        refused = server.post("otel/v1/traces", body).get("partialSuccess") or {}
        if int(refused.get("rejectedSpans") or 0):
            raise SystemExit(f"Langfuse refused {refused['rejectedSpans']} observations: {refused.get('errorMessage')}")
    for i in range(0, len(scores), 100):
        server.post("scores", scores[i : i + 100])
    print(f"sent {summary} -> {host} ({experiment})\nopen {host}/project/sabor-evals/traces")
    return 0


if __name__ == "__main__":
    sys.exit(main())
