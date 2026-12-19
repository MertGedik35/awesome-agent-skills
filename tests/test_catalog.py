import copy
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("catalog", ROOT / "scripts" / "catalog.py")
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog.load(catalog.CATALOG)
        cls.metrics = catalog.load(catalog.METRICS)

    def test_catalog_is_valid(self):
        self.assertGreater(catalog.validate(self.data, self.metrics), 0)

    def test_generated_readme(self):
        self.assertEqual(catalog.render(self.data, self.metrics), catalog.README.read_text(encoding="utf-8"))

    def test_unique_id(self):
        data = copy.deepcopy(self.data)
        data["skills"].append(copy.deepcopy(data["skills"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate skill"):
            catalog.validate(data, self.metrics)

    def test_unknown_category_is_rejected(self):
        data = copy.deepcopy(self.data)
        data["skills"][0]["category"] = "not-real"
        with self.assertRaisesRegex(ValueError, "Invalid category"):
            catalog.validate(data, self.metrics)

    def test_path_traversal_is_rejected(self):
        data = copy.deepcopy(self.data)
        data["skills"][0]["source"]["skill_path"] = "../bad"
        with self.assertRaisesRegex(ValueError, "Invalid directory"):
            catalog.validate(data, self.metrics)

    def test_cross_repository_url_is_rejected(self):
        data = copy.deepcopy(self.data)
        data["skills"][0]["source"]["skill_url"] = "https://example.com/SKILL.md"
        with self.assertRaisesRegex(ValueError, "Unexpected skill link"):
            catalog.validate(data, self.metrics)

    def test_no_fake_metrics_for_missing_source(self):
        metrics = copy.deepcopy(self.metrics)
        metrics["skills"]["unknown/repo@skill"] = {"installs": 5}
        with self.assertRaisesRegex(ValueError, "Orphan skill metric"):
            catalog.validate(self.data, metrics)

    def test_search_relevance_and_publisher(self):
        result = catalog.search(self.data, self.metrics, category="testing", publisher="first-party", limit=100)
        self.assertTrue(result)
        self.assertTrue(all(s["category"] == "testing" and s["publisher_type"] == "first-party" for s in result))

    def test_install_order_and_metric_scope(self):
        result = catalog.search(self.data, self.metrics, sort="installs", limit=1000)
        known = [s["metrics"]["skill"]["installs"] for s in result if s["metrics"]["skill"] is not None]
        self.assertEqual(known, sorted(known, reverse=True))
        self.assertTrue(all("stars" not in (s["metrics"]["skill"] or {}) for s in result))

    def test_missing_values_sort_last(self):
        sample = [{"id": "missing", "n": None}, {"id": "zero", "n": 0}, {"id": "known", "n": 3}]
        self.assertEqual([s["id"] for s in catalog.ranked(sample, lambda s: s["n"])], ["known", "zero", "missing"])

    def test_search_json_retains_source(self):
        result = catalog.search(self.data, self.metrics, query="visual", limit=10)
        self.assertTrue(result)
        self.assertTrue(all(s["source"]["skill_url"].endswith("/SKILL.md") for s in result))

if __name__ == "__main__":
    unittest.main()
