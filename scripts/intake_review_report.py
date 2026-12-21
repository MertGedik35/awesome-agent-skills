"""Allowlisted decision report for the owner-approved maintainer draft only."""
import re

from .revision_source import checked_sha

START = "<!-- intake-decision-v1:start -->"
END = "<!-- intake-decision-v1:end -->"
COUNTS = ("skills", "files", "license_candidates", "static_signals",
          "requirement_signals", "warnings", "generated_files")


def summarize(inspection, bundle):
    """Derive only numeric observations from the already validated inspection."""
    report = inspection["report"]
    if report != bundle["report"] or report["status"] != "human_review_required":
        raise ValueError("Incomplete inspection")
    reviews = report["reviews"]
    if len(reviews) != len(inspection["revisions"]["records"]) or any("error_type" in r for r in reviews):
        raise ValueError("Incomplete review records")
    result = {
        "base": report["base_sha"], "head": report["head_sha"],
        "report_sha256": bundle["approval_payload"]["report_sha256"],
        "skills": len(reviews),
        "files": sum(len(r["inventory"]) for r in reviews),
        "license_candidates": sum(len(r["licenses"]["candidates"]) for r in reviews),
        "static_signals": sum(len(f["signals"]) for r in reviews for f in r["static"]["files"]),
        "requirement_signals": sum(len(r["requirements"]["signals"]) for r in reviews),
        "warnings": len(report.get("warnings", [])),
        "generated_files": len(bundle["files"]),
    }
    return validate(result, report["base_sha"], report["head_sha"])


def validate(value, base, head, report_hash=None):
    if not isinstance(value, dict) or set(value) != set(COUNTS) | {"base", "head", "report_sha256"}:
        raise ValueError("Unexpected decision summary")
    if checked_sha(value["base"]) != base or checked_sha(value["head"]) != head:
        raise ValueError("Decision identity mismatch")
    digest = value["report_sha256"]
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid report hash")
    if report_hash is not None and digest != report_hash:
        raise ValueError("Decision report hash mismatch")
    if any(type(value[k]) is not int or not 0 <= value[k] <= 10**8 for k in COUNTS):
        raise ValueError("Invalid decision count")
    if not value["skills"] or not value["generated_files"]:
        raise ValueError("Empty decision summary")
    return value


def format_report(summary, number, candidate, ci, run=None):
    if type(number) is not int or number < 1:
        raise ValueError("Invalid PR number")
    checked_sha(candidate)
    validate(summary, summary["base"], summary["head"])
    if ci not in ("pending", "not_verified", "passed"):
        raise ValueError("Unknown CI state")
    if ci == "passed" and (type(run) is not int or run < 1):
        raise ValueError("CI run identity required")
    if ci != "passed" and run is not None:
        raise ValueError("Unexpected CI identity")
    root = "https://github.com/MertGedik35/awesome-agent-skills"
    ci_text = f"[3/3 passed]({root}/actions/runs/{run})" if ci == "passed" else (
        "Awaiting exact-candidate CI" if ci == "pending" else "Not verified; maintainer investigation required")
    rows = [
        START, "## Maintainer decision report",
        f"- Original PR: [#{number}]({root}/pull/{number}) (remains open)",
        f"- Approved source head: `{summary['head']}`",
        f"- Approved base: `{summary['base']}`",
        f"- Exact candidate: `{candidate}`",
        f"- Inspection report SHA-256: `{summary['report_sha256']}`",
        f"- Reviewed skills / inventoried files: {summary['skills']} / {summary['files']}",
        f"- License candidates: {summary['license_candidates']} (human interpretation required)",
        f"- Static security/privacy signals: {summary['static_signals']} (heuristic; not a safety certification)",
        f"- Requirement signals: {summary['requirement_signals']} (necessity and compatibility unknown)",
        f"- Inspection warnings: {summary['warnings']} (review source verification-date corrections and other warnings)",
        f"- Generated files: {summary['generated_files']}; offline validation passed during reproduction",
        f"- Pinned evidence: [revision registry]({root}/blob/{candidate}/evidence/revisions.json), "
        f"[selective evidence index]({root}/tree/{candidate}/evidence/index)",
        f"- Exact-candidate catalog CI: {ci_text}",
        "- Runtime checks: not executed; no runtime or licensing claims inferred.",
        "- Review remaining: evaluate signals, license candidates and requirements, and verify original attribution.",
        "- Merge authorization: **not granted**. Explicit owner approval is required.",
        END,
    ]
    return "\n".join(rows)


def replace_report(body, block):
    if not isinstance(body, str) or len(body) > 50000:
        raise ValueError("Unsupported PR body")
    if START not in body and END not in body:
        return body.rstrip() + "\n\n" + block + "\n"
    if body.count(START) != 1 or body.count(END) != 1 or body.index(START) > body.index(END):
        raise ValueError("Ambiguous decision report marker")
    start, end = body.index(START), body.index(END) + len(END)
    return body[:start] + block + body[end:]
