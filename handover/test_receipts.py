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
    # Only the injected profile omits policy on both sides. Signed
    # membership binds the full decision history, including its root.
    if (not verified or task["service"] != "protected"
            or receipt.get("policy") != task.get("policy")
            or any(receipt[k] != task[k] for k in BINDINGS)):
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

    def test_decisions_at_the_same_period(self):
        data = json.loads((HERE / "receipts.json").read_text())
        left = [7] * 32
        right = left[:-1] + [8]
        for task_policy, reply_policy, expected in [
            (left, left, ("satisfied", 114480)),
            (left, right, ("unmatched", None)),
            (left, None, ("unmatched", None)),
            (None, left, ("unmatched", None)),
        ]:
            with self.subTest(task=task_policy, reply=reply_policy):
                task = data["task"].copy()
                reply = data["receipt"].copy()
                if task_policy is not None:
                    task["policy"] = task_policy
                if reply_policy is not None:
                    reply["policy"] = reply_policy
                self.assertEqual(evaluate(task, reply, 28830, verified=True,
                                          persisted=True, cancelled=False), expected)

    def test_agreeing_on_a_different_service_cannot_satisfy_protection(self):
        data = json.loads((HERE / "receipts.json").read_text())
        for record in ("task", "receipt"):
            data[record]["service"] = "cache"
        self.assertEqual(evaluate(data["task"], data["receipt"], 28830,
                                  verified=True, persisted=True, cancelled=False),
                         ("unmatched", None))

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
