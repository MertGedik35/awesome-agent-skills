import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from scripts.bounded_requests import BoundedRequests, CollectionPaused
from scripts.catalog import github_json
from scripts.intake_quota import SharedQuotaGuard
from scripts.intake_summary import public_summary


def headers(remaining=101, limit=1000):
    return {"X-RateLimit-Resource": "core", "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(remaining), "X-RateLimit-Reset": "1800000000"}


class QuotaTests(unittest.TestCase):
    def test_reserve_and_latched_pause(self):
        guard = SharedQuotaGuard()
        calls = []
        def request(path, *, response_observer):
            calls.append(path)
            response_observer(headers(102 - len(calls)))
            return {"ok": True}
        bounded = BoundedRequests(lambda p: guard.request(request, p), retries=2)
        self.assertEqual(bounded("/repos/test/one"), {"ok": True})
        self.assertEqual(bounded("/repos/test/one"), {"ok": True})
        for path in ("/repos/test/two", "/repos/test/three"):
            with self.assertRaises(CollectionPaused) as caught:
                bounded(path)
            self.assertEqual(caught.exception.reason, "shared_quota_reserve")
            self.assertEqual(caught.exception.details, {"rate_limit_reset_epoch": 1800000000})
        self.assertEqual(len(calls), 2)
        self.assertEqual(bounded.retry_count, 0)
        self.assertEqual(bounded.pause.reason, "shared_quota_reserve")

    def test_missing_invalid_or_wrong_resource(self):
        for bad in ({}, dict(headers(), **{"X-RateLimit-Resource": "search"}),
                    headers(1001), dict(headers(), **{"X-RateLimit-Reset": "private-marker"})):
            with self.subTest(bad=bad), self.assertRaises(CollectionPaused) as caught:
                SharedQuotaGuard().observe(bad)
            self.assertEqual(caught.exception.reason, "quota_unknown")
            self.assertEqual(caught.exception.details, {})

    def test_dynamic_reserve(self):
        SharedQuotaGuard().observe(headers(7, 60))
        with self.assertRaises(CollectionPaused):
            SharedQuotaGuard().observe(headers(6, 60))

    def test_header_observer_before_body(self):
        class Response:
            headers = headers(100)
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self, *args):
                raise AssertionError("Paused response must not be read")
        with patch("scripts.catalog.urllib.request.build_opener") as opener:
            opener.return_value.open.return_value = Response()
            with self.assertRaises(CollectionPaused):
                SharedQuotaGuard().request(github_json, "/repos/test/repo")

    def test_concurrent_cooperative_reserve(self):
        # Independent workers observe a single provider allowance. At most one
        # in-flight request per worker can enter the reserve, not a hard lock.
        remaining = 140
        lock = threading.Lock()
        def request(path, *, response_observer):
            nonlocal remaining
            with lock:
                remaining -= 1
                observed = remaining
            response_observer(headers(observed))
            return {}
        def worker(number):
            guard = SharedQuotaGuard()
            transport = BoundedRequests(lambda p: guard.request(request, p), request_budget=100)
            for i in range(100):
                try:
                    transport(f"/repos/test/{number}-{i}")
                except CollectionPaused as exc:
                    return exc.reason
            self.fail("Worker did not pause")
        with ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(worker, range(16)))
        self.assertEqual(results, ["shared_quota_reserve"] * 16)
        self.assertGreaterEqual(remaining, 85)
        self.assertLessEqual(remaining, 100)

    def test_safe_blocked_summary(self):
        report = {"status": "blocked", "base_sha": "a"*40, "head_sha": "b"*40,
                  "pause_reason": "shared_quota_reserve",
                  "pause_details": {"rate_limit_reset_epoch": 1800000000,
                                    "arbitrary": "private-marker", "retry_after_seconds": "bad"}}
        result = public_summary({"report": report})
        self.assertEqual(result["pause_reason"], "shared_quota_reserve")
        self.assertEqual(result["rate_limit_reset_epoch"], 1800000000)
        self.assertNotIn("private-marker", json.dumps(result))
        self.assertNotIn("retry_after_seconds", result)
        report["status"] = "human_review_required"
        self.assertNotIn("pause_reason", public_summary({"report": report}))


    def test_decision_report_paused(self):
        from scripts.intake_decision_report import decision_report
        report = {"status": "blocked", "base_sha": "a"*40, "head_sha": "b"*40,
                  "pause_reason": "shared_quota_reserve",
                  "pause_details": {"rate_limit_reset_epoch": 1800000000}}
        result = decision_report("inspection", {"report": report})
        self.assertEqual(result["next_action"], "retry_after_provider_pause")
        self.assertFalse(result["publication_authorized"])
        self.assertFalse(result["merge_authorized"])
