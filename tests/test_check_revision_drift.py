import copy
import unittest
from unittest.mock import patch
from scripts.check_revision_drift import compare


class DriftReportTests(unittest.TestCase):
    def setUp(self):
        self.skill = {"id": "owner/repo@skill", "source": {}}
        self.baseline = {"commit": "a"*40, "manifest_blob": "b"*40, "directory_tree": "c"*40}

    @patch("scripts.check_revision_drift.resolve_current")
    def test_supporting_file_change_preserves_baseline(self, resolve):
        resolve.return_value = ("d"*40, "b"*40, "e"*40)
        before = copy.deepcopy(self.baseline)
        result = compare(self.skill, self.baseline, None)
        self.assertEqual(result["status"], "directory_changed")
        self.assertEqual(result["previous"], before)
        self.assertEqual(self.baseline, before)

    @patch("scripts.check_revision_drift.resolve_current")
    def test_unavailable_not_success(self, resolve):
        resolve.side_effect = OSError("unavailable")
        result = compare(self.skill, self.baseline, None)
        self.assertEqual(result["status"], "unavailable")
        self.assertNotIn("current", result)

    @patch("scripts.check_revision_drift.resolve_current")
    def test_inconsistent_identity_rejected(self, resolve):
        resolve.return_value = ("a"*40, "b"*40, "e"*40)
        with self.assertRaises(ValueError):
            compare(self.skill, self.baseline, None)
