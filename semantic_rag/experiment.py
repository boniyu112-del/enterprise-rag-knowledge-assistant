"""Run from the project root. Default command evaluates keyword retrieval only."""
import json
import sys
from statistics import mean
from time import perf_counter

from .cases import ROOT, GROUPS, QUESTIONS, DEV
from .core import Request, Fault
from .retrieve import Engine


def metrics(actual: list, gold: set) -> tuple:
    if not gold:
        return None, None, not actual
    top = actual[:3]
    recall = len(set(top) & gold) / len(gold)
    rr = next((1/i for i, key in enumerate(top, 1) if key in gold), 0)
    return recall, rr, None


def evaluate(engine: Engine, mode: str, emit=print) -> None:
    for name, labels in GROUPS.items():
        scores = []
        for q, gold in labels.items():
            start = perf_counter()
            result = engine.run(Request(query=q, mode=mode), ask=False)
            hits = [(r["source"]["path"], r["source"]["chunk_id"]) for r in result["results"]]
            if result["code"] not in ("OK", "NO_MATCH"):
                raise Fault("UNEXPECTED_STATUS")
            scores.append(metrics(hits, gold))
            emit(json.dumps(dict(mode=mode, group=name, query=q, hits=hits, metrics=scores[-1],
                                 ms=round((perf_counter()-start)*1000, 3))))
        rec, rr, negatives = ([v[i] for v in scores if v[i] is not None] for i in range(3))
        emit(json.dumps(dict(mode=mode, group=name, positive=len(rec), recall=mean(rec),
                             mrr=mean(rr), correct_negative=sum(negatives), negatives=len(negatives))))


def calibrate(db, snap, provider, emit) -> None:
    provider.threshold = -1
    positive, negative = [], []
    for q, target in DEV.items():
        rows = db.query(snap, q)
        if target is None:
            negative.append(rows[0][1])
        elif target in dict(rows):
            positive.append(dict(rows)[target])
        else:
            raise Fault("CALIBRATION_MISSED")
    emit(json.dumps(dict(positive=positive, negative=negative)))
    if min(positive) <= max(negative):
        raise Fault("NO_DEV_SEPARATION")
    provider.threshold = (min(positive) + max(negative)) / 2
    emit(json.dumps(dict(threshold=provider.threshold)))


def run_live() -> None:
    from .live import Official, HOME
    from .index import Index, snapshot
    from .budget import Ledger
    from datetime import datetime, timezone

    HOME.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(HOME / "budget.sqlite")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    with (HOME / (stamp + ".jsonl")).open("x", encoding="utf8") as evidence:
        def record(line):
            print(line, file=evidence, flush=True)
            print(line, flush=True)

        try:
            with Official(ledger) as provider:
                provider.verify()
                record('{"models_visible":true}')
                db = Index(HOME / "index", provider)
                try:
                    snap = snapshot(ROOT)
                    db.build(snap)
                    calibrate(db, snap, provider, record)
                    engine = Engine(ROOT, db, provider)
                    for mode in ("keyword", "semantic", "hybrid"):
                        evaluate(engine, mode, record)
                    for query in QUESTIONS:
                        answer = engine.run(Request(query=query), ask=True)
                        record(json.dumps(dict(query=query, code=answer["code"],
                                               generated=answer["generation_called"],
                                               claims=answer["claims"],
                                               sources=[(h["id"],h["source"]["path"],
                                                         h["source"]["chunk_id"])
                                                        for h in answer["results"]])))
                    from .live_ui import verify_ui
                    verify_ui(engine, record)
                finally:
                    db.close()
        except Exception as exc:
            code = exc.code if isinstance(exc, Fault) else "LOCAL_OR_PROVIDER_ERROR"
            record(json.dumps(dict(stopped=code)))
            raise SystemExit(1) from None
        finally:
            record(json.dumps(ledger.summary()))


if __name__ == "__main__":
    if sys.argv[1:] == ["--live"]:
        run_live()
    elif not sys.argv[1:]:
        evaluate(Engine(ROOT, None, None), "keyword")
    else:
        raise SystemExit("expected no options or --live")
