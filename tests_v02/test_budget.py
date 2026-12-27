"""No network. Each case gets its own throwaway spending ledger."""
import tempfile
import unittest
from pathlib import Path

from semantic_rag.budget import Ledger
from semantic_rag.core import Fault
from semantic_rag.experiment import metrics


class BudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'demo.db'
        self.log = Ledger(self.file)

    def test_pending_survives_restart(self):
        self.log.reserve('generation', 2000)
        with self.assertRaises(Fault):
            Ledger(self.file).reserve('query', 15)

    def test_over_budget_before_send(self):
        with self.assertRaises(Fault):
            Ledger(self.file, limit=1000).reserve('generation', 10)

    def test_limit_across_sessions(self):
        key = self.log.reserve('document', 9999)
        self.log.settle(key, 1000)
        with self.assertRaises(Fault):
            Ledger(self.file).reserve('document', 9999)

    def test_settle_once(self):
        key = self.log.reserve('generation', 2500)
        self.log.settle(key, 2000, 400, 1000)
        self.assertEqual(self.log.summary()['nano_usd'], 2625000)
        with self.assertRaises(Fault):
            self.log.settle(key, 10)

    def test_oversize(self):
        for kind, size in [('query',513),('generation',4001),('document',50001)]:
            with self.subTest(kind=kind), self.assertRaises(Fault):
                self.log.reserve(kind, size)

    def test_inconsistent_usage_stops_ledger(self):
        key = self.log.reserve('generation', 2000)
        with self.assertRaises(Fault):
            self.log.settle(key, 1000, 801)
        with self.assertRaises(Fault):
            self.log.reserve('query', 10)

    def test_ranking(self):
        self.assertEqual(metrics(['a','b','b','c'], {'b','c'}), (0.5,0.5,None))
        self.assertEqual(metrics([], {'b'}), (0,0,None))
        self.assertEqual(metrics([], set()), (None,None,True))
        self.assertEqual(metrics(['a'], set()), (None,None,False))
