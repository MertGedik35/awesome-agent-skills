import unittest
from scripts.intake_acceptance import classify_report
from scripts.intake_summary import public_summary


def review(*, rules=(), license_status="human_review_required", file_status="static_review"):
    return {
        "skill_id": "example/repo@skill",
        "licenses": {
            "status": license_status,
            "candidates": [{"path": "LICENSE"}] if license_status != "license_unknown" else [],
        },
        "static": {
            "files": [{
                "path": "SKILL.md",
                "status": file_status,
                "signals": [{"rule": rule, "line": 1} for rule in rules],
            }],
        },
    }


class AcceptanceTests(unittest.TestCase):
    def report(self, **overrides):
        payload = {
            "status": "human_review_required",
            "base_sha": "a" * 40,
            "head_sha": "b" * 40,
            "reviews": [review()],
            "warnings": [],
        }
        payload.update(overrides)
        return payload

    def test_routine_never_authorizes_publication_or_merge(self):
        result = classify_report(self.report())
        self.assertEqual(result["acceptance_class"], "routine")
        self.assertFalse(result["publication_authorized"])
        self.assertFalse(result["merge_authorized"])
        self.assertEqual(result["next_action"], "owner_review")

    def test_paid_or_credential_signals_are_exceptional(self):
        result = classify_report(self.report(reviews=[review(rules=("paid-operation", "credential-transfer"))]))
        self.assertEqual(result["acceptance_class"], "exceptional")
        self.assertIn("paid-operation", result["acceptance_reasons"])
        self.assertFalse(result["publication_authorized"])

    def test_mutable_url_is_elevated(self):
        result = classify_report(self.report(reviews=[review(rules=("mutable-instruction-url",))]))
        self.assertEqual(result["acceptance_class"], "elevated")
        self.assertEqual(result["signal_rules"], ["mutable-instruction-url"])

    def test_unknown_license_is_exceptional(self):
        result = classify_report(self.report(reviews=[review(license_status="license_unknown")]))
        self.assertEqual(result["acceptance_class"], "exceptional")
        self.assertIn("license_unknown", result["acceptance_reasons"])

    def test_blocked_inspection_stays_blocked(self):
        result = classify_report(self.report(status="blocked", reviews=[{"error_type": "TimeoutError"}]))
        self.assertEqual(result["acceptance_class"], "blocked")
        self.assertEqual(result["next_action"], "maintainer_investigation")

    def test_public_summary_exposes_class_without_raw_review_text(self):
        report = self.report(reviews=[review(rules=("remote-installer",))])
        report["reviews"][0]["static"]["files"][0]["path"] = "PRIVATE_MARKER"
        summary = public_summary({"report": report, "candidate": "PRIVATE_MARKER"})
        self.assertEqual(summary["acceptance_class"], "exceptional")
        self.assertEqual(summary["signal_rules"], ["remote-installer"])
        self.assertNotIn("PRIVATE_MARKER", str(summary))
        self.assertFalse(summary["publication_authorized"])

    def test_blocked_summary_exposes_safe_reasons_without_paths(self):
        report = self.report(status="blocked", reviews=[
            review(file_status="unreviewed_binary"),
            {"skill_id": "example/repo@other", "error_type": "TimeoutError",
             "path": "PRIVATE_MARKER"},
        ])
        report["reviews"][0]["static"]["files"][0]["path"] = "PRIVATE_MARKER"
        summary = public_summary({"report": report, "candidate": "PRIVATE_MARKER"})
        self.assertEqual(summary["acceptance_class"], "blocked")
        self.assertEqual(summary["block_reasons"], ["review_error", "unreviewed_binary"])
        self.assertNotIn("PRIVATE_MARKER", str(summary))
        self.assertNotIn("TimeoutError", str(summary))
        self.assertFalse(summary["publication_authorized"])
