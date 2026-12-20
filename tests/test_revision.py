import unittest
from scripts.revision import classify
class DriftTests(unittest.TestCase):
    def test_unchanged(self): self.assertEqual(classify(('a','b','c'),('a','b','c')), 'unchanged')
    def test_unrelated(self): self.assertEqual(classify(('a','b','c'),('d','b','c')), 'commit_only')
    def test_manifest(self): self.assertEqual(classify(('a','b','c'),('d','e','f')), 'manifest_changed')
    def test_supporting(self): self.assertEqual(classify(('a','b','c'),('d','b','f')), 'directory_changed')
    def test_unavailable(self): self.assertEqual(classify(('a','b','c'),None), 'unavailable')
    def test_inconsistent(self):
        with self.assertRaises(ValueError): classify(('a','b','c'),('a','b','f'))
