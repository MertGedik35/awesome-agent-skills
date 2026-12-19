import copy
import importlib.util
import json
import unittest
from pathlib import Path


@unittest.skipUnless(importlib.util.find_spec("jsonschema"), "schema dependency not installed")
class RequirementsSchemaTests(unittest.TestCase):
    def setUp(self):
        from jsonschema import Draft202012Validator, FormatChecker
        schema = json.loads((Path(__file__).resolve().parents[1] /
                             "schemas/requirements.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        self.validator = Draft202012Validator(schema, format_checker=FormatChecker())
        self.record = {
            "skill_id": "owner/repo@skill", "commit": "a" * 40,
            "directory_tree": "b" * 40, "observed_on": "2026-12-19",
            "reporter": "fixture", "affiliation": "unknown",
            "requirements": [{"capability": "subagent", "necessity": "required",
                              "source_path": "SKILL.md", "source_blob": "c" * 40}],
        }

    def valid(self, record):
        return self.validator.is_valid({"schema_version": "0.1.0", "records": [record]})

    def test_required_capability(self):
        self.assertTrue(self.valid(self.record))

    def test_conditional_capability_requires_condition(self):
        requirement = self.record["requirements"][0]
        requirement["necessity"] = "conditional"
        self.assertFalse(self.valid(self.record))
        requirement["condition"] = "When interface design is unclear"
        self.assertTrue(self.valid(self.record))

    def test_required_capability_rejects_condition(self):
        self.record["requirements"][0]["condition"] = "unexpected"
        self.assertFalse(self.valid(self.record))

    def test_invalid_source_paths(self):
        for path in ("../SKILL.md", "nested/../SKILL.md", "/SKILL.md", "nested\\SKILL.md"):
            with self.subTest(path=path):
                record = copy.deepcopy(self.record)
                record["requirements"][0]["source_path"] = path
                self.assertFalse(self.valid(record))

    def test_unknown_is_not_empty_verified_requirements(self):
        self.record["requirements"] = []
        self.assertFalse(self.valid(self.record))

    def test_invalid_revision_and_date(self):
        for field, value in (("commit", "main"), ("directory_tree", "short"),
                             ("observed_on", "2026-02-30")):
            with self.subTest(field=field):
                record = copy.deepcopy(self.record)
                record[field] = value
                self.assertFalse(self.valid(record))

    def test_no_unverified_compatibility_claim(self):
        self.record["compatible"] = True
        self.assertFalse(self.valid(self.record))
