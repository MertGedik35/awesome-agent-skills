import ctypes
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.review_public_evidence import (
    MAX_BYTES,
    build_report,
    render_json,
    review_signals,
)

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "review_public_evidence.py"
TOKEN = "ghp_" + "X" * 36
USER_PATH = "/home/" + "fictional-user/report"
WINDOWS_PATH = "C:\\Users\\fictional-user\\report"


def run_cli(args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
    )


def decode_cli(result):
    return result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


class PublicEvidenceReviewTests(unittest.TestCase):
    def test_synthetic_signals(self):
        examples = {
            "private-key": "-----BEGIN PRIVATE KEY-----",
            "github-token": TOKEN,
            "aws-access-key": "AKIA" + "X" * 16,
            "local-user-path": USER_PATH,
            "credential-url": "https://example:placeholder@example.invalid/",
        }
        for rule, value in examples.items():
            with self.subTest(rule=rule):
                self.assertIn((rule, 2), review_signals("safe\n" + value))

    def test_public_identifiers_are_allowed(self):
        self.assertEqual(review_signals(
            "https://github.com/example/project/blob/main/SKILL.md\n"
            "commit: " + "a" * 40 + "\n"
            "https://cdn.example.invalid/home/docs\n"
            "See /usr/local/share/doc and C:/Program Files/tool"), [])

    def test_results_do_not_echo_input(self):
        self.assertEqual(review_signals(TOKEN), [("github-token", 1)])

    def test_json_escaped_token_and_path_are_detected(self):
        escaped_token = "".join("\\u%04x" % ord(char) for char in TOKEN)
        payload = '{"note":"%s","path":"%s"}' % (escaped_token, WINDOWS_PATH.replace("\\", "\\\\"))
        findings = review_signals(payload)
        self.assertIn(("github-token", 1), findings)
        self.assertIn(("local-user-path", 1), findings)
        rendered = json.dumps(findings)
        self.assertNotIn(TOKEN, rendered)
        self.assertNotIn("fictional-user", rendered)

    def test_malformed_json_text_still_returns_raw_signals(self):
        self.assertEqual(review_signals("{]\n" + TOKEN), [("github-token", 2)])


class PublicEvidenceCliTests(unittest.TestCase):
    def write(self, directory, name, content, encoding="utf-8"):
        path = Path(directory) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding=encoding, newline="\n")
        return path

    def review(self, root, *paths, fmt="json"):
        args = ["--root", str(root), "--format", fmt, *[str(path) for path in paths]]
        result = run_cli(args, cwd=root)
        stdout, stderr = decode_cli(result)
        return result, stdout, stderr

    def test_committed_public_evidence_is_clean(self):
        result = run_cli(["--format", "json", "evidence"])
        stdout, stderr = decode_cli(result)
        self.assertEqual(result.returncode, 0, stdout + stderr)
        report = json.loads(stdout)
        self.assertTrue(report["ok"])
        self.assertGreaterEqual(len(report["inputs"]), 3)
        self.assertEqual(stderr, "")
        self.assertNotIn(TOKEN, stdout)

    def test_cli_does_not_echo_secrets_or_personal_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            secret = self.write(root, "note.json", json.dumps({
                "token": TOKEN,
                "path": WINDOWS_PATH,
                "home": USER_PATH,
            }))
            result, stdout, stderr = self.review(root, secret, fmt="text")
            combined = stdout + stderr
            self.assertEqual(result.returncode, 1)
            self.assertIn("github-token", stdout)
            self.assertIn("local-user-path", stdout)
            self.assertNotIn(TOKEN, combined)
            self.assertNotIn("fictional-user", combined)
            self.assertNotIn(str(root), combined)

    def test_json_report_is_deterministic_and_machine_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sample = self.write(root, "sample.json", '{"commit":"%s"}' % ("a" * 40))
            first, stdout_a, _ = self.review(root, sample)
            second, stdout_b, _ = self.review(root, sample)
            self.assertEqual(first.returncode, 0)
            self.assertEqual(stdout_a, stdout_b)
            self.assertTrue(stdout_a.endswith("\n"))
            self.assertNotIn("\r", stdout_a)
            report = json.loads(stdout_a)
            self.assertEqual(report["schema_version"], "1.0.0")
            self.assertEqual(report["tool"], "review_public_evidence")
            self.assertTrue(report["ok"])
            self.assertEqual(report["inputs"][0]["path"], "sample.json")
            self.assertEqual(report["inputs"][0]["status"], "clean")
            self.assertEqual(stdout_a, render_json(build_report([sample], root)))

    def test_malformed_and_duplicate_json_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            broken = self.write(root, "broken.json", "{")
            duplicate = self.write(root, "duplicate.json", '{"a":1,"a":2}')
            constant = self.write(root, "nan.json", '{"value":NaN}')
            for path, reason in (
                (broken, "malformed-json"),
                (duplicate, "duplicate-json-key"),
                (constant, "malformed-json"),
            ):
                with self.subTest(reason=reason, name=path.name):
                    result, stdout, stderr = self.review(root, path)
                    report = json.loads(stdout)
                    self.assertEqual(result.returncode, 1)
                    self.assertFalse(report["ok"])
                    self.assertEqual(report["inputs"][0]["reason"], reason)
                    self.assertNotIn("NaN", stdout)
                    self.assertNotIn('{"a":1,"a":2}', stdout)
                    self.assertEqual(stderr, "")

    def test_oversized_and_non_utf8_inputs_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            huge = self.write(root, "huge.json", b"{" + b"a" * (MAX_BYTES + 8) + b"}")
            binary = self.write(root, "binary.md", b"\xff\xfe not utf-8")
            nul = self.write(root, "nul.md", b"ok\x00hidden")
            for path, reason in (
                (huge, "too-large"),
                (binary, "unsupported-encoding"),
                (nul, "unsupported-encoding"),
            ):
                with self.subTest(reason=reason):
                    result, stdout, _ = self.review(root, path)
                    report = json.loads(stdout)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(report["inputs"][0]["reason"], reason)

    def test_unsafe_paths_and_directories_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "root"
            outside = Path(directory) / "outside.json"
            root.mkdir()
            outside.write_text('{"ok":true}\n', encoding="utf-8")
            nested = self.write(root, "nested/clean.json", '{"ok":true}')
            traversal = root / ".." / "outside.json"
            missing = root / "missing.json"
            result, stdout, stderr = self.review(root, traversal)
            report = json.loads(stdout)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(report["inputs"][0]["reason"], "path-escape")
            self.assertIsNone(report["inputs"][0]["path"])
            self.assertNotIn("outside.json", stdout + stderr)
            result, stdout, _ = self.review(root, missing)
            self.assertEqual(json.loads(stdout)["inputs"][0]["reason"], "unreadable")
            result, stdout, _ = self.review(root, nested.parent)
            report = json.loads(stdout)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(report["inputs"][0]["path"], "nested/clean.json")

    def test_symlink_inputs_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = self.write(root, "real.json", '{"ok":true}')
            link = root / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable")
            result, stdout, stderr = self.review(root, link)
            report = json.loads(stdout)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(report["inputs"][0]["reason"], "symlink")
            self.assertNotIn("real.json", stdout + stderr)

    def test_output_file_is_exclusive_utf8_lf(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sample = self.write(root, "sample.json", '{"ok":true}')
            output = root / "report.json"
            first = run_cli(
                ["--root", str(root), "--format", "json", "--output", str(output), str(sample)],
                cwd=root,
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(first.stdout, b"")
            data = output.read_bytes()
            self.assertNotIn(b"\r", data)
            self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
            self.assertTrue(data.endswith(b"\n"))
            second = run_cli(
                ["--root", str(root), "--format", "json", "--output", str(output), str(sample)],
                cwd=root,
            )
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual(output.read_bytes(), data)

    def test_windows_short_root_and_long_paths_are_equivalent(self):
        if os.name != "nt":
            self.skipTest("Windows short paths are unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sample = self.write(root, "sample.json", '{"ok":true}')
            buffer = ctypes.create_unicode_buffer(512)
            if not ctypes.windll.kernel32.GetShortPathNameW(str(root), buffer, 512):
                self.skipTest("short path conversion failed")
            short = buffer.value
            if os.path.normcase(short) == os.path.normcase(str(root)):
                self.skipTest("filesystem did not emit a distinct short path")
            result = run_cli(
                ["--root", short, "--format", "json", os.path.join(short, "sample.json")],
                cwd=root,
            )
            stdout, stderr = decode_cli(result)
            self.assertEqual(result.returncode, 0, stdout + stderr)
            report = json.loads(stdout)
            self.assertTrue(report["ok"])
            self.assertEqual(report["inputs"][0]["path"], "sample.json")
            mixed = run_cli(
                ["--root", short, "--format", "json", str(sample)],
                cwd=root,
            )
            mixed_stdout, mixed_stderr = decode_cli(mixed)
            self.assertEqual(mixed.returncode, 0, mixed_stdout + mixed_stderr)
            self.assertTrue(json.loads(mixed_stdout)["ok"])

    def test_false_positive_guards_in_cli_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sample = self.write(root, "public.json", json.dumps({
                "url": "https://github.com/example/project/blob/main/SKILL.md",
                "commit": "a" * 40,
                "docs": "https://cdn.example.invalid/home/docs",
            }))
            result, stdout, _ = self.review(root, sample)
            self.assertEqual(result.returncode, 0, stdout)
            self.assertTrue(json.loads(stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
