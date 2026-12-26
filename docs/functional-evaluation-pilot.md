# Functional evaluation pilot

Status: protocol with limited executed pilots; see linked reports and limitations. Related: #14.

## Scope

Evaluate one exact skill revision in one declared host/model/tool environment. Use synthetic tasks and an isolated workspace. Inspect all relevant upstream instructions and dependencies before activation; do not grant credentials or production access. Participation is vendor-neutral.

## Procedure

1. Collect the pinned revision and validate the revision record.
2. Record host, model, OS, tool versions, permissions and activation evidence. If activation cannot be demonstrated, describe manual application instead; do not label it native activation.
3. Define the task, fixtures, expected observable behavior and pass/fail criteria before execution.
4. Run a baseline without the skill and a matched run with the skill, using fresh equivalent workspaces and the same available tools. Record prompt, configuration, run IDs, outputs, errors and any deviations. Repeat where feasible; disclose sample size and nondeterminism.
5. Compare observable results against the predefined criteria, not subjective impressions. Report failures and inconclusive runs as well as passes. A task pass does not establish causal improvement or general compatibility.
6. Submit the revision and evaluation records with an HTTPS link to sanitized reproducible evidence. Record limitations and affiliation. Validate locally; maintainers review evidence separately.

## Initial candidate tasks

- Architecture decision records: given a synthetic decision with two alternatives, produce an ADR that identifies context, decision, alternatives and consequences. Check these required elements against the fixture.
- Test-driven development: implement a small pure function from a synthetic specification. Capture a failing test before implementation, then passing tests after implementation and the final regression run. Verify the sequence from actual logs or commits, not retrospective claims.

These tasks are proposals, not completed experiments. No external skill execution is authorized by this document.

## Regression

Repeat the same task and criteria after a skill revision or environment change. Preserve earlier observations; link both runs in the evidence report. Do not transfer a previous pass to a new revision. The current schema represents each run as a functional observation; paired regression analysis remains in the linked report until a dedicated schema is agreed.

## Executed pilot: TDD-001 (2026-12-26)

See [the manual functional report](../evaluation/reports/tdd-001/report.md) and [predeclared fixture](../evaluation/fixtures/tdd-001/task.md). The assistant observed the expected assertion failure before changing the stub, then the original test passed, then all three fixture tests passed in the original and fresh replay directories. Exact pinned source files were read and hash-checked, not executed. This is one manually assisted trial, one replay, not independent model trials. Fresh baseline and native activation remain blocked. No causal improvement or automatic regression certification follows.
