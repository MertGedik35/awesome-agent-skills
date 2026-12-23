import os
import unittest
from unittest.mock import patch

from scripts.intake_refresh import plan, REPO
from scripts.intake_publication import maintainer_branch
from scripts.intake_review_candidate import draft, api, native_ci, PREFIX, JOBS

BASE, OLD, HEAD, SHA, NEW = [c * 40 for c in "abcde"]
BRANCH = maintainer_branch(53, HEAD, BASE)


def side(ref, sha):
    return dict(repo=dict(full_name=REPO), ref=ref, sha=sha)


class Refresh(unittest.TestCase):
    def setUp(self):
        self.original = dict(number=53, state="open", head=side("feature", HEAD),
                             base=side("main", BASE))
        self.old = dict(number=63, state="open", draft=True, merged_at=None,
                        user=dict(login="github-actions[bot]"), base=side("main", BASE),
                        head=side(maintainer_branch(53, HEAD, OLD), SHA),
                        body=f"Maintainer-prepared candidate for original PR #53.\n\n"
                             f"Original head: `{HEAD}`\nApproved base: `{OLD}`\nCandidate: `{SHA}`\n")
        self.rows = [self.original, self.old]
        self.writes = []

    def test_open_and_manual_recovery(self):
        expected = [dict(pr=53, head=HEAD, previous=63)]
        self.assertEqual(plan(self.rows, BASE), expected)
        self.assertFalse(plan(self.rows, OLD))
        self.old["state"] = "closed"
        self.assertFalse(plan(self.rows, BASE))
        self.assertEqual(plan(self.rows, BASE, True), expected)
        self.rows.append(dict(self.old, number=62, merged_at="earlier"))
        self.assertFalse(plan(self.rows, BASE, True))

    def test_mismatches(self):
        for change in [dict(draft=False), dict(user=dict(login="other")),
                       dict(head=side(self.old["head"]["ref"], NEW)), dict(body=""),
                       dict(base=side("other", OLD)), dict(merged_at="merged")]:
            self.assertFalse(plan([self.original, dict(self.old, **change)], BASE))
        self.original["head"]["sha"] = NEW
        self.assertFalse(plan(self.rows, BASE))

    def request(self, path, *, fields=None, body=None, patch=False):
        if body:
            self.writes.append((path, body))
            if patch:
                self.assertEqual((path, body), (PREFIX + "/pulls/63", {"state": "closed"}))
                self.old.update(body)
                return self.old
            self.rows.append(dict(self.old, number=65, state="open", head=side(BRANCH, NEW)))
            return self.rows[-1]
        if path == PREFIX + "/pulls":
            return self.rows
        return next(p for p in self.rows if path == PREFIX + "/pulls/" + str(p["number"]))

    def publish(self, target):
        return draft(53, BASE, HEAD, NEW, BRANCH, self.request, lambda *a: None, target)

    def test_explicit_replacement_only(self):
        for target in ("", "53", "63.0"):
            with self.assertRaises(ValueError):
                self.publish(target)
        self.assertFalse(self.writes)
        self.assertEqual(self.publish("63"), 65)
        self.assertEqual(self.publish("63"), 65)
        self.assertEqual(len(self.writes), 2)
        self.assertEqual(self.original["state"], "open")

    def test_prior_merge_blocks_closure(self):
        self.rows.append(dict(self.old, number=60, state="closed", merged_at="earlier"))
        with self.assertRaises(ValueError):
            self.publish("63")
        self.assertFalse(self.writes)

    @patch.dict(os.environ, GH_TOKEN="default", INTAKE_PR_TOKEN="distinct")
    @patch("scripts.intake_review_candidate.subprocess.run")
    def test_token_scope(self, run):
        run.return_value.stdout = b"{}"
        for path, body, patching, token in [
                ("/pulls", None, False, "default"), ("/pulls", {"draft": True}, False, "distinct"),
                ("/pulls/63", {"state": "closed"}, True, "default"),
                ("/actions/workflows/catalog.yml/dispatches", {"ref": BRANCH}, False, "default")]:
            api(PREFIX + path, body=body, patch=patching, creation_token="distinct")
            env = run.call_args.kwargs["env"]
            self.assertEqual(env["GH_TOKEN"], token)
            self.assertNotIn("INTAKE_PR_TOKEN", env)

    def test_native_checks(self):
        run = dict(id=9, head_sha=SHA, head_branch=self.old["head"]["ref"],
                   head_repository=dict(full_name=REPO), event="pull_request",
                   pull_requests=[dict(number=63)], status="completed", conclusion="success")
        def request(path, **kw):
            if path.endswith("/runs"):
                return dict(total_count=1, workflow_runs=[run])
            if path.endswith("/jobs"):
                return dict(total_count=3, jobs=[dict(name=j, conclusion="success") for j in JOBS])
            return self.old
        def verify():
            return native_ci(63, run["head_branch"], SHA, lambda: None, request, lambda _: None)
        self.assertEqual(verify(), 9)
        for links in ([], [dict(number=63), dict(number=66)]):
            run.update(pull_requests=links)
            with self.assertRaises(ValueError):
                verify()
        run.update(pull_requests=[dict(number=63)])
        run["conclusion"] = "action_required"
        with self.assertRaises(ValueError):
            verify()
        run.update(conclusion="success", pull_requests=[dict(number=66)])
        with self.assertRaises(ValueError):
            verify()
