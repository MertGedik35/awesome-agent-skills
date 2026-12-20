import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("jsonschema"), "schema dependency not installed")
class CompareCliTests(unittest.TestCase):
    def test_revision_comparison_and_missing_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skill = "owner/repo@skill"
            revisions = []
            evaluations = []
            for run, commit, tree, outcome in (("a","a","b","pass"),("b","c","d","fail")):
                revisions.append(dict(skill_id=skill,commit=commit*40,directory_tree=tree*40,
                                      manifest_blob="e"*40,declared_version=None,observed_on="2026-12-19"))
                evaluations.append(dict(skill_id=skill,commit=commit*40,directory_tree=tree*40,
                    run_id=run,kind="functional",application_mode="manual",
                    task_fixture=dict(url="https://example.com/task",sha256="a"*64),
                    rubric=dict(url="https://example.com/rubric",sha256="b"*64),
                    environment=dict(host="fixture",host_version="1",model="fixture",model_version="1",os="linux",tools=[]),
                    method="Synthetic fixture",outcome=outcome,observed_on="2026-12-19",
                    reporter="fixture",affiliation="unknown",evidence_url="https://example.com/evidence",
                    limitations=["Synthetic test only"]))
            for name, data in (("catalog",{"skills":[{"id":skill}]}),
                               ("revisions",{"schema_version":"1.0.0","records":revisions}),
                               ("evaluations",{"schema_version":"1.0.0","records":evaluations})):
                (root/(name+".json")).write_text(json.dumps(data),encoding="utf-8")
            cmd = [sys.executable,str(ROOT/"scripts/compare_evidence.py")]
            for name in ("catalog","revisions","evaluations"):
                cmd.extend(["--"+name,str(root/(name+".json"))])
            result = subprocess.run(cmd+["--before","a","--after","b"],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout),dict(before="a",after="b",axis="revision",signal="regression",independently_verified=False))
            missing = subprocess.run(cmd+["--before","a","--after","missing"],capture_output=True,text=True)
            self.assertEqual(missing.returncode,1)
            self.assertEqual(missing.stdout,"")
