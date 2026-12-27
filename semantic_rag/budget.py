"""Fail-closed, process-safe first-round ledger. All amounts are integer nanodollars."""
from contextlib import closing
from pathlib import Path
import sqlite3

from .core import Fault

USD = 1_000_000_000
LIMITS = {"document": (1, 50000), "query": (100, 512), "generation": (50, 4000)}


class Ledger:
    def __init__(self, path: Path, limit: int = USD):
        self.path = path
        if type(limit) is not int or not 0 <= limit <= USD:
            raise Fault("BUDGET_CONFIG")
        self.limit = limit
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS calls(
                id INTEGER PRIMARY KEY, started TEXT DEFAULT CURRENT_TIMESTAMP,
                kind TEXT, bound INTEGER, reserved INTEGER, state TEXT DEFAULT 'pending',
                inputs INTEGER, outputs INTEGER, cached INTEGER, cost INTEGER)""")

    def reserve(self, kind: str, size: int) -> int:
        count, maximum = LIMITS[kind]
        if type(size) is not int or not 0 < size <= maximum:
            raise Fault("INPUT_CAP", 429)
        # Hold even the full model context price if usage cannot be recovered.
        hold = 400000 * 750 + 800 * 4500 if kind == "generation" else maximum * 20
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            spent, pending, used = db.execute("""
                SELECT coalesce(sum(cost),0), count(*) FILTER(WHERE state!='settled'),
                       count(*) FILTER(WHERE kind=?) FROM calls""", (kind,)).fetchone()
            if pending or spent + hold > self.limit or used >= count:
                raise Fault("BUDGET_BLOCKED", 429)
            return db.execute("INSERT INTO calls(kind,bound,reserved) VALUES(?,?,?)",
                              (kind, size, hold)).lastrowid

    def settle(self, key: int, inputs: int, outputs: int = 0, cached: int = 0) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT kind,bound,reserved FROM calls WHERE id=? AND state='pending'",
                             (key,)).fetchone()
            if not row or any(type(x) is not int or x < 0 for x in (inputs, outputs, cached)):
                raise Fault("INVALID_USAGE")
            kind, bound, hold = row
            if not 0 < inputs <= bound or cached > inputs or outputs > 800:
                raise Fault("INVALID_USAGE")
            if kind == "generation":
                cost = (inputs - cached) * 750 + cached * 75 + outputs * 4500
            else:
                if cached or outputs:
                    raise Fault("INVALID_USAGE")
                cost = inputs * 20
            if cost > hold:
                raise Fault("INVALID_USAGE")
            db.execute("""UPDATE calls SET state='settled',inputs=?,outputs=?,cached=?,cost=?
                          WHERE id=?""", (inputs, outputs, cached, cost, key))

    def summary(self) -> dict:
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("""SELECT kind,count(*),sum(inputs),sum(outputs),sum(cached),
                                sum(cost),sum(CASE WHEN state='pending' THEN reserved ELSE 0 END)
                                FROM calls GROUP BY kind""").fetchall()
        return dict(nano_usd=sum(r[5] or 0 for r in rows), held=sum(r[6] for r in rows),
                    usage={r[0]: dict(zip(('calls','input','output','cached','nano_usd','held'),
                                          r[1:])) for r in rows})
