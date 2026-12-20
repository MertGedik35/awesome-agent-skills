import unittest
from scripts.review_public_evidence import review_signals


class PublicEvidenceReviewTests(unittest.TestCase):
    def test_synthetic_signals(self):
        examples = {
            "private-key": "-----BEGIN PRIVATE KEY-----",
            "github-token": "ghp_" + "X" * 36,
            "aws-access-key": "AKIA" + "X" * 16,
            "local-user-path": "/home/" + "fictional-user/report",
            "credential-url": "https://example:placeholder@example.invalid/",
        }
        for rule, value in examples.items():
            with self.subTest(rule=rule):
                self.assertIn((rule, 2), review_signals("safe\n" + value))

    def test_public_identifiers_are_allowed(self):
        self.assertEqual(review_signals(
            "https://github.com/example/project/blob/main/SKILL.md\n"
            "commit: " + "a" * 40), [])

    def test_results_do_not_echo_input(self):
        self.assertEqual(review_signals("ghp_" + "Z" * 36),
                         [("github-token", 1)])
