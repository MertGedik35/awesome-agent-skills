# TDD-003 — observed reproduction

2026-12-19. Actual container execution, Python 3.13.5, Linux-6.18.64-x86_64-with-glibc2.41.

In a temporary directory, write test_retry.py:
```python
import unittest
from retry import retry_delay
class RetryTests(unittest.TestCase):
    def test_first_retry(self):
        self.assertEqual(retry_delay(1), 1)
```
Write retry.py with retry_delay(attempt) returning 0. Execute python -B -m unittest -v. Then replace return value with 1 and repeat.

Observed RED: AssertionError: 0 != 1; Ran 1 test in 0.001s; FAILED (failures=1); exit 1.
Observed GREEN: Ran 1 test in 0.000s; OK; exit 0.

This execution is directly observed. It does not retroactively establish execution provenance of earlier reports. Manual demonstration only, same assistant, no baseline or native activation. Not a functional effectiveness or compatibility pass.
