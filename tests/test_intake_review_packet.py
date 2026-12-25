import unittest
from scripts.intake_review_packet import review_packet
from scripts.intake_summary import public_summary


def report(*, rules=(), status="human_review_required"):
    reviews = [] if status == "blocked" else [{
        "licenses": {"status": "human_review_required", "candidates": [{"path": "LICENSE"}]},
        "static": {"files": [{
            "path": "SKILL.md",
            "status": "static_review",
            "signals": [{"rule": rule, "line": 1} for rule in rules],
        }]},
    }]
    if status == "blocked":
        reviews = [{"error_type": "TimeoutError"}]
    return {
        "status": status,
        "base_sha": "a" * 40,
        "head_sha": "b" * 40,
        "reviews": reviews,
        "warnings": [],
    }


class ReviewPacketTests(unittest.TestCase):
    def test_groups_receipts_without_authorizing_writes(self):
        packet = review_packet([
            {"report": report()},
            public_summary({"report": report(rules=("mutable-instruction-url",))}),
            {"report": report(rules=("paid-operation",))},
            {"report": report(status="blocked")},
        ])
        self.assertEqual(packet["counts"], {
            "blocked": 1, "exceptional": 1, "elevated": 1, "routine": 1,
        })
        self.assertFalse(packet["publication_authorized"])
        self.assertFalse(packet["merge_authorized"])
        self.assertEqual(packet["next_action"], "owner_review")
        for group in packet["groups"].values():
            for row in group:
                self.assertFalse(row["publication_authorized"])
                self.assertFalse(row["merge_authorized"])

    def test_private_report_text_is_not_copied(self):
        payload = report(rules=("remote-installer",))
        payload["reviews"][0]["static"]["files"][0]["path"] = "PRIVATE_MARKER"
        packet = review_packet([{"report": payload, "candidate": "PRIVATE_MARKER"}])
        self.assertEqual(packet["groups"]["exceptional"][0]["signal_rules"], ["remote-installer"])
        self.assertNotIn("PRIVATE_MARKER", str(packet))

    def test_unknown_receipt_fails_closed(self):
        with self.assertRaises(ValueError):
            review_packet([{"status": "human_review_required"}])
