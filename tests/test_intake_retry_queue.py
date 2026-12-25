import unittest
from datetime import datetime, timezone
from pathlib import Path
from scripts.intake_retry_queue import (MAX_BATCH, MAX_RETRIES, PREFIX, REPO,
                                        artifacts, plan, receipt, parse_artifact)

ROOT = Path(__file__).resolve().parents[1]

HEAD = "b" * 40
BASE = "a" * 40
NOW = 1800000000


def paused(**fields):
    report = {"head_sha": HEAD, "base_sha": BASE, "stage": "inspection", "status": "blocked",
              "publication_authorized": False, "merge_authorized": False,
              "next_action": "retry_after_provider_pause", "pause_reason": "shared_quota_reserve"}
    report.update(fields)
    return report


class QueueTests(unittest.TestCase):
    def test_provider_pause_backoff_and_exhaustion(self):
        report = paused(rate_limit_reset_epoch=NOW+4000, retry_after_seconds=5000)
        name, result = receipt(39, HEAD, 0, report, NOW, 1)
        self.assertIn("-sdeferred-", name)
        self.assertEqual(result["due"], NOW+5060)
        _, result = receipt(39, HEAD, 1, paused(), NOW, 1)
        self.assertEqual(result["due"], NOW+1800)
        _, result = receipt(39, HEAD, MAX_RETRIES, report, NOW, 1)
        self.assertEqual((result["state"],result["due"]),("exhausted",0))
        _, result = receipt(39, HEAD, 0, paused(retry_after_seconds=8*86400), NOW, 1)
        self.assertEqual(result["state"], "exhausted")

    def test_nonprovider_or_unauthorized_never_retried(self):
        for report in (None, paused(pause_reason="request_budget"), paused(merge_authorized=True),
                       paused(head_sha="c"*40), paused(stage="complete")):
            _, result = receipt(39, HEAD, 0, report, NOW, 1)
            self.assertEqual(result["state"], "terminal")
        with self.assertRaises(ValueError):
            receipt(0, HEAD, 0, paused(), NOW, 1)

    def row(self, number=39, attempt=0, state="deferred", due=NOW-1, run=10, ident=1, head=HEAD):
        return {"id": ident, "name": f"intake-retry-v1-p{number}-h{head}-a{attempt}-s{state}-d{due}-r1",
                "expired": False, "created_at": datetime.fromtimestamp(NOW, timezone.utc).isoformat(),
                "workflow_run": {"id": run}}

    def api(self, rows, *, bad_runs=(), closed=(), moved=(), active=()):
        def read(path, fields=None):
            if path.endswith("/workflows/contributor-intake.yml"):
                return {"id": 1, "path": ".github/workflows/contributor-intake.yml"}
            if path.endswith("/workflows/contributor-retry.yml"):
                return {"id": 2, "path": ".github/workflows/contributor-retry.yml"}
            if path.endswith("/actions/artifacts"):
                start = (fields["page"] - 1) * fields["per_page"]
                return {"total_count": len(rows), "artifacts": rows[start:start + fields["per_page"]]}
            if "/actions/runs/" in path:
                rid = int(path.rsplit("/", 1)[1])
                return {"id": rid, "workflow_id": 99 if rid in bad_runs else 1,
                        "event":"pull_request_target","head_branch":"fork",
                        "repository":{"full_name":REPO}, "run_attempt":1,
                        "status":"in_progress" if rid in active else "completed"}
            if "/pulls/" in path:
                number = int(path.rsplit("/", 1)[1])
                return {"number":number,"state":"closed" if number in closed else "open",
                        "base":{"repo":{"full_name":REPO},"ref":"main"},
                        "head":{"sha":"c"*40 if number in moved else HEAD}}
            raise AssertionError(path)
        return read

    def test_due_only_and_claims_prevent_duplicates(self):
        old = self.row()
        self.assertEqual(plan(self.api([old]), NOW), [{"pr":39,"head":HEAD,"attempt":1}])
        claim = self.row(attempt=1, state="claimed", due=0, run=11, ident=2)
        self.assertEqual(plan(self.api([old,claim]), NOW), [])
        later = self.row(attempt=1, due=NOW+100, run=11, ident=3)
        self.assertEqual(plan(self.api([old,claim,later]), NOW), [])
        self.assertEqual(plan(self.api([old,claim,later]), NOW+100),
                         [{"pr":39,"head":HEAD,"attempt":2}])
        terminal = self.row(attempt=1, state="terminal", due=0, run=11, ident=4)
        self.assertEqual(plan(self.api([old,claim,later,terminal]), NOW+100), [])

    def test_foreign_workflow_cannot_enqueue_or_suppress(self):
        old=self.row()
        fake=self.row(state="terminal",due=0,run=99,ident=2)
        self.assertEqual(plan(self.api([old,fake],bad_runs=(99,)), NOW),
                         [{"pr":39,"head":HEAD,"attempt":1}])
        self.assertEqual(plan(self.api([self.row(run=99)],bad_runs=(99,)), NOW), [])
        self.assertEqual(plan(self.api([old],active=(10,)), NOW), [])

    def test_changed_closed_pr_and_batch_limit(self):
        rows=[self.row(number=n,ident=n,run=n) for n in range(1,10)]
        selected=plan(self.api(rows,closed=(1,),moved=(2,)),NOW)
        self.assertEqual([x["pr"] for x in selected],list(range(3,3+MAX_BATCH)))

    def test_artifact_identity_and_history(self):
        self.assertIsNone(parse_artifact(dict(self.row(),expired=True)))
        self.assertIsNone(parse_artifact(self.row(attempt=3)))
        self.assertIsNone(parse_artifact(self.row(state="terminal",due=NOW)))
        with self.assertRaises(ValueError):
            list(artifacts(lambda *args: {"total_count":2,"artifacts":[self.row()]}))


    def test_retry_workflow_provenance_and_rotating_window(self):
        old = self.row()
        claim = self.row(attempt=1, state="claimed", due=0, run=11, ident=2)
        base_api = self.api([old, claim])
        def retry_api(path, fields=None):
            result = base_api(path, fields)
            if path.endswith("/actions/runs/11"):
                result.update(workflow_id=2, event="schedule", head_branch="main")
            return result
        self.assertEqual(plan(retry_api, NOW), [])
        rows = [self.row(number=n, ident=n, run=n) for n in range(1,31)]
        first = plan(self.api(rows), NOW)
        second = plan(self.api(rows), NOW+1800)
        self.assertTrue(first and second)
        self.assertTrue({x["pr"] for x in first}.isdisjoint(x["pr"] for x in second))


    def test_interrupted_claim_recovery_consumes_attempt(self):
        old = self.row()
        claim = self.row(attempt=1, state="claimed", due=0, run=11, ident=2)
        self.assertEqual(plan(self.api([old,claim]), NOW+1799), [])
        self.assertEqual(plan(self.api([old,claim]), NOW+1800), [{"pr":39,"head":HEAD,"attempt":2}])
        self.assertEqual(plan(self.api([old,claim],active=(11,)), NOW+1800), [])
        exhausted = self.row(attempt=3, state="claimed", due=0, run=12, ident=3)
        self.assertEqual(plan(self.api([old,claim,exhausted]), NOW+86400), [])
        self.assertEqual(plan(self.api([old,claim],moved=(39,)), NOW+1800), [])


    def test_hundred_queued_submissions_drain_in_bounded_batches(self):
        rows = [self.row(number=n, ident=n, run=n) for n in range(1,101)]
        completed = set()
        for sweep in range(150):
            batch = plan(self.api(rows), NOW + sweep*1800)
            self.assertLessEqual(len(batch), MAX_BATCH)
            for item in batch:
                number = item["pr"]
                self.assertNotIn(number, completed)
                completed.add(number)
                rows.append(self.row(number=number, attempt=1, state="terminal", due=0,
                                     run=100+number, ident=100+number))
            if len(completed) == 100:
                break
        self.assertEqual(len(completed), 100)

    def test_discovery_initial_claim_without_truncated_file_filter(self):
        base = self.api([])
        def read(path, fields=None):
            if path == PREFIX + "/pulls":
                return [{"number": n, "state": "open", "draft": False,
                         "base": {"ref": "main", "repo": {"full_name": REPO}},
                         "head": {"sha": HEAD}} for n in (50, 53, 56, 57)]
            if path.endswith("/files"):
                raise AssertionError("Discovery must not exclude PRs using truncated file lists")
            return base(path, fields)
        batch = plan(read, NOW, discover=True)
        self.assertEqual({x["pr"] for x in batch}, {50, 53, 56, 57})
        self.assertTrue(all(x["attempt"] == 0 for x in batch))
        claim = self.row(number=50, attempt=0, state="claimed", due=0)
        self.assertEqual(plan(self.api([claim]), NOW+1800),
                         [{"pr": 50, "head": HEAD, "attempt": 1}])

    def test_discovery_rotates_beyond_first_hundred(self):
        base = self.api([])
        def read(path, fields=None):
            if path == PREFIX + "/pulls":
                page = fields["page"]
                read.last_page = 12
                return [{"number": (page-1)*20+n, "state": "open", "draft": False,
                         "base": {"ref": "main", "repo": {"full_name": REPO}},
                         "head": {"sha": HEAD}} for n in range(1,21)]
            if path.endswith("/files"):
                return [{"filename": "skills.json"}]
            return base(path, fields)
        seen = set()
        for sweep in range(12):
            seen.update(x["pr"] for x in plan(read, NOW+sweep*1800, discover=True))
        self.assertTrue(any(n > 200 for n in seen))

    def test_discovery_visits_all_positions_on_twenty_pages(self):
        base = self.api([])
        def read(path, fields=None):
            if path == PREFIX + "/pulls":
                read.last_page = 20
                return [{"number": (fields["page"]-1)*20+n, "state": "open",
                         "draft": False, "base": {"ref": "main", "repo": {"full_name": REPO}},
                         "head": {"sha": HEAD}} for n in range(1,21)]
            if path.endswith("/files"):
                return [{"filename": "skills.json"}]
            return base(path, fields)
        seen = set()
        for sweep in range(400):
            seen.update(x["pr"] for x in plan(read, NOW+sweep*1800, discover=True))
        self.assertEqual(seen, set(range(1,401)))

    def test_discovery_reserves_slot_during_retry_backlog(self):
        base = self.api([self.row(number=n, ident=n, run=n) for n in range(1,10)])
        def read(path, fields=None):
            if path == PREFIX + "/pulls":
                return [{"number": 50, "state": "open", "draft": False,
                         "base": {"ref": "main", "repo": {"full_name": REPO}},
                         "head": {"sha": HEAD}}]
            if path.endswith("/files"):
                return [{"filename": "skills.json"}]
            return base(path, fields)
        batch = plan(read, NOW, discover=True)
        self.assertEqual(len(batch), MAX_BATCH)
        self.assertIn({"pr": 50, "head": HEAD, "attempt": 0}, batch)

    def test_cancelled_intake_leaves_claim_without_terminal_receipt(self):
        text = (ROOT / ".github/workflows/contributor-intake.yml").read_text(encoding="utf-8")
        self.assertIn("if: ${{ !cancelled() }}", text)
        self.assertIn("if: ${{ !cancelled() && steps.receipt.outputs.name != '' }}", text)
        self.assertNotIn("Record safe queue outcome\n        if: always()", text)
