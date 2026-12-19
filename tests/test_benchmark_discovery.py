import unittest

from scripts.benchmark_discovery import benchmark, collector_counts, fixture, full_lookup, selective_lookup, wire
from scripts.evidence_index import build


class BenchmarkTests(unittest.TestCase):
    def test_synthetic_shortlist_retrieves_exact_records(self):
        catalog, revisions, evaluations, _ = fixture(300)
        ids = [catalog["skills"][i]["id"] for i in (0, 40, 299)]
        buckets = {key: wire(value) for key, value in build(catalog, revisions, evaluations).items()}
        self.assertEqual(full_lookup(ids, wire(revisions), wire(evaluations)),
                         selective_lookup(ids, buckets))

    def test_cached_collection_requests_match_shared_git_objects(self):
        catalog, _, _, responses = fixture(120)
        uncached = collector_counts(catalog, responses, False)
        cached = collector_counts(catalog, responses, True)
        self.assertEqual(uncached["mock_requests"], 360)
        self.assertEqual(cached["mock_requests"], 126)
        self.assertLess(cached["mock_response_bytes"], uncached["mock_response_bytes"])

    def test_benchmark_reports_sizes_and_request_counts_without_network(self):
        result = benchmark(100, 5, 1)
        self.assertEqual(result["skills"], 100)
        self.assertEqual(result["shortlist"], 5)
        self.assertEqual(result["full_evidence_lookup"]["file_requests"], 2)
        self.assertLessEqual(result["selective_evidence_lookup"]["file_requests"], 5)
        self.assertLess(result["selective_evidence_lookup"]["uncompressed_json_bytes"],
                        result["full_evidence_lookup"]["uncompressed_json_bytes"])
        self.assertGreater(result["index_build"]["peak_python_bytes"], 0)
        self.assertEqual(result["moving_ref_audit"]["all_refs_unchanged"]["mock_requests"], 2)
        self.assertEqual(result["moving_ref_audit"]["all_refs_unchanged"]["counts"]["unchanged"], 100)
        self.assertEqual(result["revision_collection"]["all_reused"]["mock_requests"], 0)
        self.assertEqual(result["revision_collection"]["90_percent_reused"]["reused"], 90)
        self.assertEqual(result["revision_collection"]["90_percent_reused"]["collected"], 10)
        self.assertLess(result["revision_collection"]["90_percent_reused"]["mock_requests"],
                        result["revision_collection"]["cached"]["mock_requests"])
        self.assertEqual(result["route_map_evidence_lookup"]["file_requests"],
                         1 + result["selective_evidence_lookup"]["file_requests"])
        self.assertEqual(result["route_map_evidence_lookup"]["uncompressed_json_bytes"],
                         result["route_map_evidence_lookup"]["routing_map_bytes"] +
                         result["selective_evidence_lookup"]["uncompressed_json_bytes"])
