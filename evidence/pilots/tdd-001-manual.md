# TDD-001 manual application

Date: 2026-12-19. Historical execution claims below were not supported by a recorded execution tool result and are withdrawn. The code and output excerpts are illustrative only. Manually consulted upstream SKILL.md and writing-good-tests.md at obra/superpowers commit 522986dabe61efd8bee711a6ffe30df679cf6195.

Synthetic task: first retry delay must be one second. The initial placeholder returned zero. The test catches an incorrect zero delay.

Test (unchanged across both runs):

```python
import unittest
from retry import retry_delay
class RetryTests(unittest.TestCase):
    def test_first_retry_has_one_second_delay(self):
        self.assertEqual(retry_delay(1), 1)
```

Initial placeholder: `def retry_delay(attempt): return 0`.

Command: `python -m unittest discover -v`.

Illustrative RED output (unverified):
```
test_first_retry_has_one_second_delay (test_retry.RetryTests.test_first_retry_has_one_second_delay) ... FAIL
AssertionError: 0 != 1
Ran 1 test in 0.001s
FAILED (failures=1)
```

Illustrative minimal implementation: `def retry_delay(attempt): return 1`.

Illustrative GREEN output (unverified):
```
test_first_retry_has_one_second_delay (test_retry.RetryTests.test_first_retry_has_one_second_delay) ... ok
Ran 1 test in 0.000s
OK
```

The full synthetic workspace suite contains one test. This is a narrow manual demonstration, not a general retry implementation. The placeholder was created before the test, no native activation or independent baseline was performed, and no independent reviewer or complete repository regression was run in this environment. No controlled functional evaluation pass or strict full-skill compliance is claimed.
