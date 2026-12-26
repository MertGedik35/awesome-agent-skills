import importlib.util
import tempfile
import unittest
from pathlib import Path
from scripts.validate_evidence import read_json, validate_documents


class JsonInputTests(unittest.TestCase):
    def test_duplicate_keys_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text('{"records": [], "records": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                read_json(path)

    def test_nonstandard_json_constants_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for value in ("NaN", "Infinity", "-Infinity"):
                with self.subTest(value=value):
                    path.write_text('{"value": '+value+'}', encoding="utf-8")
                    with self.assertRaises(ValueError):
                        read_json(path)


@unittest.skipUnless(importlib.util.find_spec("jsonschema"), "schema dependency not installed")
class EvidenceSchemaTests(unittest.TestCase):
    def setUp(self):
        self.skill = "owner/repo@skill"
        self.catalog = {"skills": [{"id": self.skill}]}
        self.revision = dict(skill_id=self.skill, commit="a"*40, manifest_blob="b"*40,
                             directory_tree="c"*40, declared_version=None, observed_on="2026-12-19")
        self.evaluation = dict(skill_id=self.skill, commit="a"*40, directory_tree="c"*40,
                               kind="static", environment=dict(host=None, host_version=None,
                               model=None, model_version=None, os=None, tools=[]),
                               method="Synthetic fixture", outcome="unknown", observed_on="2026-12-19",
                               reporter="fixture", affiliation="unknown",
                               evidence_url="https://example.com/fixture", limitations=["Not real evidence"])
    def validate(self):
        validate_documents(self.catalog, {"schema_version":"1.0.0","records":[self.revision]},
                           {"schema_version":"1.0.0","records":[self.evaluation]})
    def test_valid(self):
        self.validate()
    def test_invalid_date(self):
        from jsonschema.exceptions import ValidationError
        self.revision["observed_on"] = "2026-02-30"
        with self.assertRaises(ValidationError):
            self.validate()
    def test_invalid_url(self):
        from jsonschema.exceptions import ValidationError
        self.evaluation["evidence_url"] = "http://example.com"
        with self.assertRaises(ValidationError):
            self.validate()
    def test_wrong_tree(self):
        self.evaluation["directory_tree"] = "d"*40
        with self.assertRaises(ValueError):
            self.validate()
    def test_extra_field(self):
        from jsonschema.exceptions import ValidationError
        self.evaluation["quality_score"] = 100
        with self.assertRaises(ValidationError):
            self.validate()

    def test_manual_activation_pass_rejected(self):
        from jsonschema.exceptions import ValidationError
        self.evaluation.update(kind="activation", outcome="pass", application_mode="manual")
        with self.assertRaises(ValidationError):
            self.validate()

    def test_activation_pass_without_mode_rejected(self):
        from jsonschema.exceptions import ValidationError
        self.evaluation.update(kind="activation", outcome="pass")
        with self.assertRaises(ValidationError):
            self.validate()

    def test_native_activation_pass_structurally_valid(self):
        self.evaluation.update(kind="activation", outcome="pass", application_mode="native")
        self.validate()

    def test_manual_functional_observation_valid(self):
        self.evaluation.update(kind="functional", outcome="unknown", application_mode="manual")
        self.validate()

    def test_extended_environment_valid(self):
        self.evaluation["environment"].update(os_version="1", architecture="arm64",
            runtime="python", runtime_version="3.12", permission_profile=None)
        self.validate()

    def test_extended_environment_wrong_type_rejected(self):
        from jsonschema.exceptions import ValidationError
        self.evaluation["environment"]["architecture"] = 64
        with self.assertRaises(ValidationError):
            self.validate()


    def test_path_bound_revision_is_optional_and_valid(self):
        self.revision["source"] = {"repository": "Owner/Repo", "skill_path": "nested/skill"}
        self.validate()

    def test_path_bound_revision_rejects_wrong_repository(self):
        self.revision["source"] = {"repository": "other/repo", "skill_path": "skill"}
        with self.assertRaisesRegex(ValueError, "repository"):
            self.validate()

    def test_path_bound_revision_rejects_traversal(self):
        from jsonschema.exceptions import ValidationError
        from scripts.evidence import validate_links
        self.revision["source"] = {"repository": "owner/repo", "skill_path": "../skill"}
        with self.assertRaises(ValidationError):
            self.validate()
        with self.assertRaises(ValueError):
            validate_links({self.skill}, [self.revision], [self.evaluation])
