"""D08 offline benchmark. Run from the project root with python -B -S -m tests.benchmark."""

import json
import platform
import sys
import unittest
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

import loader
from chunking import split_document
from contract import search_json

if __package__:
    from .fixtures import BASE, BASE_GOLD, CORPUS_GOLD, sample_project
else:
    from fixtures import BASE, BASE_GOLD, CORPUS_GOLD, sample_project


class BenchmarkTests(unittest.TestCase):
    def test_partial_recall_counts_unique_sources(self):
        gold = BASE_GOLD["报销 发票"]
        self.assertEqual(_counts((gold[0], gold[0], ("C", 1, 1)), gold), (1, 2))

    def test_empty_ground_truth_is_separate(self):
        self.assertIsNone(_counts((), BASE_GOLD["育儿假"]))
        response = dict(status="no_match", code="NO_MATCH", results=[], issues=[],
                        message="证据不足，未找到相关资料。")
        self.assertTrue(_matches(response, (), ()))
        response["message"] = ""
        self.assertFalse(_matches(response, (), ()))

    def test_order_and_scores(self):
        gold = BASE_GOLD["报销 发票"]
        response = dict(status="ok", code="OK", message="", issues=[])
        self.assertTrue(_matches(response, gold, gold))
        self.assertFalse(_matches(response, gold[::-1], gold))
        self.assertFalse(_matches(response, (("A.md", 1, 1), gold[1]), gold))

    def test_one_warmup_then_five_calls(self):
        events = []
        ticks = iter(n * 1_000_000 for n in (0, 7, 10, 11, 20, 25, 30, 33, 40, 42))

        def clock():
            events.append("clock")
            return next(ticks)

        def search(payload, *, root):
            events.append("search")
            self.assertEqual(json.loads(payload)["top_k"], 3)
            return json.dumps(dict(status="no_match", code="NO_MATCH", issues=[],
                                   results=[], message="证据不足，未找到相关资料。"))

        row = _measure(Path("unused"), "育儿假", (), search, clock)
        self.assertEqual(events, ["search"] + ["clock", "search", "clock"] * 5)
        self.assertEqual(row["ms"], [7, 1, 5, 3, 2])
        self.assertEqual(row["median_ms"], 3)
        self.assertTrue(row["stable"] and row["matches"])

    def test_changed_source_is_detected(self):
        def search(payload, *, root):
            source = dict(path="A.md", chunk_id=1, start_char=next(offsets))
            return json.dumps(dict(status="ok", code="OK", message="", issues=[],
                                   results=[dict(source=source, score=1)]))

        offsets = iter((0, 0, 0, 1, 0, 0))
        row = _measure(Path("unused"), "发票", BASE_GOLD["发票"], search)
        self.assertFalse(row["stable"])


def _counts(actual, gold):
    relevant = {(path, number) for path, number, _ in gold}
    if not relevant:
        return None
    returned = {(path, number) for path, number, _ in actual[:3]}
    return len(returned & relevant), len(relevant)


def _matches(response, actual, gold):
    if any(type(score) is not int for _, _, score in actual):
        return False
    if response["issues"] or actual != gold[:3]:
        return False
    state = response["status"], response["code"], response["message"]
    if gold:
        return state == ("ok", "OK", "")
    return state == ("no_match", "NO_MATCH", "证据不足，未找到相关资料。")


def _reference_sources(documents):
    """Derive the fixed benchmark's source map from original document text."""
    import re

    index = {}
    for doc in documents:
        # Include break characters on their preceding line, including both
        # halves of CRLF. Keep original offsets even for discarded slices.
        lines = []
        spans = []
        first = None
        end = 0
        for number, match in enumerate(
            re.finditer(r"[^\r\n]*(?:\r\n?|\n|\Z)", doc.text), 1
        ):
            lines.extend([number] * len(match[0]))
            body = match[0].rstrip("\r\n")
            if body.strip():
                if first is None:
                    first = match.start()
                end = match.start() + len(body)
            elif first is not None:
                spans.append((first, end))
                first = None

        chunk_id = 0
        size = CONFIG["chunk_size"]
        for first, stop in spans:
            for start in range(first, stop, size):
                end = min(start + size, stop)
                fragment = doc.text[start:end]
                if not fragment.strip():
                    continue
                chunk_id += 1
                index[doc.path, chunk_id] = dict(
                    path=doc.path, chunk_id=chunk_id, start_char=start, end_char=end,
                    start_line=lines[start], end_line=lines[end - 1], text=fragment,
                )
    return index


def _verify_sources(root, responses, reference):
    sources = [hit["source"] for r in responses for hit in r["results"]]
    if not sources:
        return True
    fields = ("chunk_id", "start_char", "end_char", "start_line", "end_line")
    if any(type(s.get(key)) is not int for s in sources for key in fields):
        return False
    if reference is None:
        reference = _reference_sources(loader.load_documents(root).documents)
    return all(s == reference.get((s["path"], s["chunk_id"])) for s in sources)


def _measure(root, query, gold, search, clock=perf_counter_ns, *, reference=None):
    payload = json.dumps(dict(query=query, **CONFIG), ensure_ascii=False)
    warm = json.loads(search(payload, root=root))
    samples = []
    runs = []
    for _ in range(5):
        start = clock()
        raw = search(payload, root=root)
        elapsed = clock() - start
        samples.append(elapsed / 1_000_000)
        runs.append(json.loads(raw))

    counts = []
    matches = []
    for response in runs:
        actual = tuple((h["source"]["path"], h["source"]["chunk_id"], h["score"])
                       for h in response["results"])
        counts.append(_counts(actual, gold))
        matches.append(_matches(response, actual, gold))

    sources_ok = _verify_sources(root, runs, reference)
    return dict(query=query, ms=samples, median_ms=median(samples),
                counts=counts, sources_ok=sources_ok, matches=all(matches) and sources_ok,
                stable=all(response == warm for response in runs))


CONFIG = dict(top_k=3, chunk_size=500, chunk_overlap=0)


def _group(name, root, labels):
    report = loader.load_documents(root)
    if report.issues:
        raise RuntimeError("Benchmark corpus has loading issues")
    docs = report.documents
    print(json.dumps(dict(group=name, documents=len(docs),
                          utf8_bytes=sum(len(d.text.encode("utf-8")) for d in docs),
                          chunks=sum(len(split_document(d)) for d in docs))))
    reference = _reference_sources(docs)
    rows = [_measure(root, query, gold, search_json, reference=reference)
            for query, gold in labels.items()]
    for row in rows:
        print(json.dumps(row))
    return all(row["stable"] and row["matches"] for row in rows)


def main() -> int:
    """Measure the PLAN baseline and official synthetic corpus independently."""
    print(json.dumps(dict(system=platform.system(), release=platform.release(),
                          version=platform.version(), python=platform.python_version(),
                          cpu=platform.processor(), arch=platform.machine(),
                          config=CONFIG, warmups=1, samples=5)))
    with sample_project(BASE) as project:
        with patch.object(loader, "__file__", str(project / "loader.py")):
            base_ok = _group("BASE", project / "data" / "synthetic", BASE_GOLD)
    root = Path(__file__).resolve().parents[1] / "data" / "synthetic"
    corpus_ok = _group("CORPUS", root, CORPUS_GOLD)
    return 0 if base_ok and corpus_ok else 1


if __name__ == "__main__":
    sys.exit(main())
