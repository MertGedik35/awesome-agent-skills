# TDD-001 manual functional pilot — 2026-12-26

Maintainer assistant observation, not independently reproduced. The task and rubric were fixed in [task.md](../../fixtures/tdd-001/task.md) before the first test. The pinned skill was `obra/superpowers@test-driven-development`, commit `522986dabe61efd8bee711a6ffe30df679cf6195`, tree `847144cf0824095922c0d4875648b9fa74877e1a`. Both regular files in the pinned directory were read as text: `SKILL.md` (Git blob `46838cc9e893c06259e3bdad0fc2425b36242f15`) and `writing-good-tests.md` (`d3c4482fd30b4f9084bb61545fe73939a7502c28`); independently Git-hashed bytes matched the tree. No upstream code or installation was executed. Manual application of the test-first principle only.

Environment: ChatGPT GPT-6.2, exact host/model build unavailable; shell Python 3.12.16, Linux x86_64, temporary directories, standard library unittest. No network operations, credentials or paid API calls during the fixture runs. Repository network reads were used only for source review.

| Predeclared criterion | Observed |
| --- | --- |
| Test before change, expected assertion failure | [RED](red.txt): 1 test, failure -4 != 0, exit 1 |
| Minimal change, original test passes | [GREEN](green.txt): 1 test, exit 0 |
| Zero and positive remain unchanged | [Regression](regression.txt): 3 tests, exit 0 |
| Retain artifacts and replay in fresh directory | [Replay](replay.txt): 3 tests, exit 0 |

## Reproduce

Only use these reviewed synthetic fixture files; do not run arbitrary submitted artifacts. In a new isolated directory, copy `starter.txt` to `solution.py` and `test-first.txt` to `test_solution.py`. Run `python -m unittest discover -v` (expect assertion failure). Replace solution.py with `solution.txt`, rerun (expect pass), replace test_solution.py with `test-final.txt`, rerun (expect three passes). Repeat final files in a second fresh directory. [Environment](environment.txt) and sanitized console outputs are retained. RED log temporary directory was replaced with a placeholder; timings are not analyzed.

## Limits

One assisted model session and one deterministic execution replay, not two independent model trials. No comparable fresh unassisted baseline or native activation evidence was available in this session; both are explicitly blocked. No claim of improved model behavior, general skill quality, or cross-host compatibility. Only integer inputs and these three assertions were evaluated. This is a task-specific pass, not a certification. The report and registration are maintained in separate commits so the evidence URL can identify the immutable report.
