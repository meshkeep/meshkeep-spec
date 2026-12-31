"""Decision oracle for one candidate receipt on an outstanding S06 task.

Inputs are prevalidated records, not wire bytes. Never erase an existing
success when considering a later candidate. Evaluate history separately.
"""
import json
from pathlib import Path
import unittest


HERE = Path(__file__).parent
BINDINGS = ("service", "site", "generation", "period", "report", "object", "request")


def evaluate(task, receipt, now, *, verified, persisted, cancelled):
    if cancelled:
        return "cancelled", None
    if not verified or any(receipt[k] != task[k] for k in BINDINGS):
        return "unmatched", None
    if not persisted:
        return "pending", None
    if now is None or now < task["started"]:
        return "unknown", None

    # Use the recorded origin of the matched request even on replay.
    until = task["started"] + receipt["remaining"] - task["uncertainty"]
    if now >= until:
        return "expired", until
    if now >= task["required_until"]:
        return "late", until
    if until < task["required_until"]:
        return "insufficient", until
    return "satisfied", until


class ReceiptTests(unittest.TestCase):
    def test_catalogue(self):
        scenarios = json.loads((HERE / "scenarios.json").read_text())
        self.assertEqual([s["id"] for s in scenarios],
                         [f"S{i:02}" for i in range(1, 11)])
        for scenario in scenarios:
            self.assertTrue(scenario["inject"] and scenario["expect"])
        self.assertEqual(scenarios[5]["vectors"], "receipts.json")

    def test_vectors(self):
        data = json.loads((HERE / "receipts.json").read_text())
        changed = set()
        for case in data["cases"]:
            with self.subTest(case=case["name"]):
                changes = case.get("receipt", {})
                changed.update(changes)
                result = evaluate(
                    data["task"], {**data["receipt"], **changes}, case["now"],
                    verified=case.get("verified", True),
                    persisted=case.get("persisted", True),
                    cancelled=case.get("cancelled", False),
                )
                self.assertEqual(list(result), case["expect"])
        self.assertTrue(set(BINDINGS) <= changed)
