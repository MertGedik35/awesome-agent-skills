# TDD-002 — executed manual demonstration

Date: 2026-12-19. Provenance correction: the initial publication preceded actual execution and was unsupported at publication time. A subsequent container execution on the same date reproduced the stated RED and GREEN results using python -B -m unittest -v. Only that subsequent execution supports this report. Skill: obra/superpowers@test-driven-development, commit 522986dabe61efd8bee711a6ffe30df679cf6195. Manifest and writing-good-tests.md consulted manually. Python 3.13.5, Linux x86_64, temporary directory.

Test written before implementation:
```python
import unittest
from retry import retry_delay
class RetryTests(unittest.TestCase):
    def test_first_retry(self):
        self.assertEqual(retry_delay(1), 1)
```

Initial retry.py returned 0. Command: python -m unittest -v.
Observed RED: AssertionError: 0 != 1; Ran 1 test; FAILED (failures=1); exit 1.
Changed retry.py to return 1. Same command.
Observed GREEN: Ran 1 test in 0.002s; OK; exit 0. RED duration: 0.001s. Platform: Linux-6.18.64-x86_64-with-glibc2.41.
Temporary directory removed after execution.

Limitations: deliberately minimal demonstration, no baseline, no independent reviewer, no native activation, no complete skill directory inspection, no general retry behavior claimed. This is a manual process observation, not a controlled skill effectiveness evaluation. Historical TDD-001 claims remain withdrawn; this is a separate actual execution.
