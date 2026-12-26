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
        for path in ("../SKILL.md", "nested/../SKILL.md", "/SKILL.md", "nested\\SKILL.md",
                     "./SKILL.md", "nested/./SKILL.md", "nested//SKILL.md", "SKILL.md/",
                     "C:/SKILL.md", "SKILL.md:stream", "%2e/SKILL.md", "SKILL.md\n"):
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


    def test_committed_requirements_match_pinned_registry(self):
        from scripts.validate_requirements import validate_requirements
        from scripts.validate_evidence import read_json
        root = Path(__file__).resolve().parents[1]
        validate_requirements(read_json(root / "skills.json"),
                              read_json(root / "evidence/revisions.json"),
                              read_json(root / "evidence/requirements.json"))

    def test_revision_link_validation(self):
        from scripts.validate_requirements import validate_requirements
        catalog = {"skills": [{"id": self.record["skill_id"]}]}
        revision = {"skill_id": self.record["skill_id"], "commit": "a" * 40,
                    "directory_tree": "b" * 40, "manifest_blob": "c" * 40,
                    "source": {"repository": "owner/repo", "skill_path": "skill"}}
        def validate(record, revisions):
            validate_requirements(catalog, {"records": revisions},
                                  {"schema_version": "0.1.0", "records": [record]})
        validate(self.record, [revision])
        for field in ("skill_id", "commit", "directory_tree"):
            with self.subTest(field=field):
                record = copy.deepcopy(self.record)
                record[field] = "other/repo@skill" if field == "skill_id" else "d" * 40
                with self.assertRaises(ValueError):
                    validate(record, [revision])
        record = copy.deepcopy(self.record)
        record["requirements"][0]["source_blob"] = "d" * 40
        with self.assertRaisesRegex(ValueError, "blob mismatch"):
            validate(record, [revision])
        unbound = dict(revision)
        del unbound["source"]
        with self.assertRaisesRegex(ValueError, "path-bound"):
            validate(self.record, [unbound])
