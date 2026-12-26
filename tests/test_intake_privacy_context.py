"""Synthetic privacy-context checks; findings stay fail-closed."""
import base64
import hashlib
import json
import unittest

from scripts.intake_acceptance import classify_report
from scripts.intake_privacy_context import privacy_finding_context
from scripts.intake_review import review_inventory
from scripts.intake_summary import public_summary
from scripts.review_public_evidence import review_text

FIXTURE = (
    "await assert.rejects(check(send,null,{localOrigin:"
    "'http://user:fixture@127.0.0.1/report'}));\n"
)
QUOTED_TRICK = (
    "for (const localOrigin of ['http://127.0.0.1:80@example.invalid']) {}\n"
)
REALISH = "Use https://alice:s3cret-value@payments.internal.example.net/v1\n"
SKILL_LEAK = "Connect with https://user:fixture@127.0.0.1/report\n"


def reviewed(raw, path="scripts/check.test.mjs"):
    sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    return review_inventory("example/sample", [{
        "path": path, "blob": sha, "size": len(raw),
    }], lambda _: {"sha": sha, "size": len(raw), "encoding": "base64",
                    "content": base64.b64encode(raw).decode()})


class PrivacyContextTests(unittest.TestCase):
    def test_fixture_context_does_not_clear_credential_url(self):
        text = FIXTURE
        self.assertEqual(review_text(text)[0]["rule"], "credential-url")
        context = privacy_finding_context(text)
        labels = context["findings"][0]["context_labels"]
        self.assertIn("finding-retained", labels)
        self.assertIn("loopback-host", labels)
        self.assertIn("userinfo-present", labels)

    def test_quoted_url_trick_stops_at_string_delimiter(self):
        context = privacy_finding_context(QUOTED_TRICK)
        labels = context["findings"][0]["context_labels"]
        self.assertIn("finding-retained", labels)
        self.assertIn("reserved-documentation-host", labels)
        self.assertIn("userinfo-loopback-literal", labels)
        self.assertNotIn("non-reserved-host", labels)
        self.assertNotIn("example.invalid", json.dumps(context))
        self.assertEqual(context["acceptance_effect"], "none")
        self.assertFalse(context["publication_authorized"])
        dumped = json.dumps(context)
        self.assertNotIn("fixture@", dumped)
        self.assertNotIn("user:fixture", dumped)

    def test_non_reserved_host_is_labeled_without_exposing_secret(self):
        context = privacy_finding_context(REALISH)
        labels = context["findings"][0]["context_labels"]
        self.assertIn("finding-retained", labels)
        self.assertTrue({"non-reserved-host", "reserved-documentation-host"} & set(labels))
        self.assertNotIn("s3cret-value", json.dumps(context))

    def test_test_path_is_not_an_exemption(self):
        fixture = reviewed(FIXTURE.encode(), path="scripts/check.test.mjs")
        skill = reviewed(SKILL_LEAK.encode(), path="SKILL.md")
        self.assertEqual(fixture["files"][0]["status"], "privacy_review_required")
        self.assertEqual(skill["files"][0]["status"], "privacy_review_required")
        self.assertEqual(
            fixture["files"][0]["privacy_context"]["findings"][0]["rule"],
            "credential-url",
        )

    def test_intake_privacy_block_is_unchanged(self):
        static = reviewed(FIXTURE.encode())
        report = {
            "status": "blocked",
            "base_sha": "a" * 40,
            "head_sha": "b" * 40,
            "reviews": [{
                "skill_id": "example/sample@skill",
                "licenses": {"status": "human_review_required",
                             "candidates": [{"path": "LICENSE"}]},
                "static": static,
            }],
        }
        classified = classify_report(report)
        self.assertEqual(classified["acceptance_class"], "blocked")
        self.assertEqual(classified["acceptance_reasons"], ["privacy_review_required"])
        self.assertFalse(classified["publication_authorized"])
        summary = public_summary({"report": report})
        self.assertIn("privacy_review_required", summary["block_reasons"])
        self.assertNotIn("privacy_context", json.dumps(summary))
        self.assertNotIn("check.test.mjs", json.dumps(summary))

    def test_clean_text_has_no_privacy_context_requirement(self):
        static = reviewed(b"Use local text only.\n", path="SKILL.md")
        self.assertEqual(static["files"][0]["status"], "static_review")
        self.assertNotIn("privacy_context", static["files"][0])


if __name__ == "__main__":
    unittest.main()
