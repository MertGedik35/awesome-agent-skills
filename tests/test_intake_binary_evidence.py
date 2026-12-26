"""Synthetic binary evidence checks; never executes untrusted content."""
import base64
import hashlib
import json
import unittest

from scripts.intake_acceptance import classify_report
from scripts.intake_binary_evidence import budget_evidence, inspect_binary_bytes
from scripts.intake_review import review_inventory
from scripts.intake_summary import public_summary

PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR"
    b"\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde"
)
GIF_2X3 = b"GIF89a" + (2).to_bytes(2, "little") + (3).to_bytes(2, "little") + b"\x00\x00\x00"
JPEG_4X5 = (
    b"\xff\xd8\xff\xc0\x00\x0b\x08"
    + (5).to_bytes(2, "big")
    + (4).to_bytes(2, "big")
    + b"\x01\x01\x11\x00"
)
WEBP_VP8X_8X9 = (
    b"RIFF" + (22).to_bytes(4, "little") + b"WEBPVP8X"
    + (10).to_bytes(4, "little")
    + b"\x00\x00\x00\x00"
    + (7).to_bytes(3, "little")
    + (8).to_bytes(3, "little")
)


def reviewed(raw, path="examples/after.png"):
    sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    return review_inventory("example/sample", [{
        "path": path, "blob": sha, "size": len(raw),
    }], lambda _: {"sha": sha, "size": len(raw), "encoding": "base64",
                    "content": base64.b64encode(raw).decode()})


class BinaryEvidenceTests(unittest.TestCase):
    def test_magic_bytes_not_extensions_identify_png(self):
        evidence = inspect_binary_bytes(PNG_1X1, declared_path="examples/after.png")
        self.assertEqual(evidence["detected_type"], "png")
        self.assertEqual(evidence["header"], {"width": 1, "height": 1})
        self.assertEqual(evidence["inspection_status"], "header_parsed")
        self.assertTrue(evidence["extension_matches_magic"])
        self.assertEqual(evidence["acceptance_effect"], "none")
        self.assertFalse(evidence["publication_authorized"])

    def test_extension_mismatch_does_not_override_magic(self):
        evidence = inspect_binary_bytes(PNG_1X1, declared_path="photo.jpg")
        self.assertEqual(evidence["detected_type"], "png")
        self.assertFalse(evidence["extension_matches_magic"])

    def test_gif_jpeg_and_webp_headers_are_bounded(self):
        self.assertEqual(inspect_binary_bytes(GIF_2X3)["header"], {"width": 2, "height": 3})
        self.assertEqual(inspect_binary_bytes(JPEG_4X5)["header"], {"width": 4, "height": 5})
        self.assertEqual(inspect_binary_bytes(WEBP_VP8X_8X9)["header"], {"width": 8, "height": 9})

    def test_truncated_and_unknown_bytes_fail_closed(self):
        truncated = inspect_binary_bytes(PNG_1X1[:12], declared_path="x.png")
        self.assertEqual(truncated["detected_type"], "png")
        self.assertEqual(truncated["inspection_status"], "truncated_header")
        self.assertIsNone(truncated["header"])
        unknown = inspect_binary_bytes(b"\xffnot-an-image", declared_path="payload.png")
        self.assertEqual(unknown["detected_type"], "unknown")
        self.assertEqual(unknown["inspection_status"], "unknown_type")
        self.assertFalse(unknown["extension_matches_magic"])

    def test_executable_magic_is_recorded_without_acceptance(self):
        evidence = inspect_binary_bytes(b"MZ" + b"\x00" * 16, declared_path="tool.exe")
        self.assertEqual(evidence["detected_type"], "pe")
        self.assertTrue(evidence["executable_magic"])
        self.assertFalse(evidence["publication_authorized"])

    def test_over_budget_bytes_are_not_parsed(self):
        raw = PNG_1X1 + b"\x00" * (256 * 1024)
        evidence = inspect_binary_bytes(raw, declared_path="huge.png")
        self.assertEqual(evidence["inspection_status"], "over_budget")
        self.assertIsNone(evidence["header"])
        budget = budget_evidence(300304, 256 * 1024)
        self.assertEqual(budget["inspection_status"], "over_budget")
        self.assertEqual(budget["acceptance_effect"], "none")

    def test_intake_attaches_evidence_and_stays_blocked(self):
        static = reviewed(PNG_1X1)
        item = static["files"][0]
        self.assertEqual(item["status"], "unreviewed_binary")
        self.assertEqual(item["binary_evidence"]["detected_type"], "png")
        self.assertEqual(item["binary_evidence"]["sha256"], hashlib.sha256(PNG_1X1).hexdigest())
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
        self.assertFalse(classified["publication_authorized"])
        summary = public_summary({"report": report})
        self.assertIn("unreviewed_binary", summary["block_reasons"])
        self.assertNotIn("binary_evidence", json.dumps(summary))
        self.assertNotIn(item["path"], json.dumps(summary))

    def test_nul_utf8_remains_unreviewed_binary(self):
        static = reviewed(b"header\0secret", path="notes.txt")
        self.assertEqual(static["files"][0]["status"], "unreviewed_binary")
        self.assertEqual(static["files"][0]["binary_evidence"]["detected_type"], "unknown")

    def test_oversized_inventory_records_budget_without_fetch(self):
        def request(_path):
            raise AssertionError("oversized blobs must not be fetched")
        static = review_inventory("example/sample", [{
            "path": "examples/before.png", "blob": "a" * 40, "size": 300304,
        }], request)
        item = static["files"][0]
        self.assertEqual(item["status"], "unreviewed_budget")
        self.assertEqual(item["binary_evidence"]["inspection_status"], "over_budget")
        self.assertEqual(item["binary_evidence"]["size"], 300304)
        self.assertFalse(item["binary_evidence"]["publication_authorized"])


if __name__ == "__main__":
    unittest.main()
