"""Bounded, read-only durable intake retry queue backed by Actions artifacts.

Only artifact names from verified trusted workflow runs are interpreted. Never
download artifact payloads, publish candidates, merge, or contact contributors.
"""
import argparse
import datetime
import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .catalog import NoRedirect
from .intake_quota import SharedQuotaGuard
from .revision_source import checked_sha

REPO = "mertgedik35/awesome-agent-skills"
PREFIX = "/repos/" + REPO
MAX_RETRIES = 3
MAX_BATCH = 4
MAX_PAGES = 20
MAX_REQUESTS = 100
MAX_GROUPS = 15
MAX_PROVENANCE_ROWS = 4
PAUSES = {"shared_quota_reserve", "rate_limited", "server_retry_after"}
NAME = re.compile(r"intake-retry-v1-p([1-9][0-9]{0,9})-h([0-9a-f]{40})-a([0-3])-s(deferred|terminal|claimed|exhausted)-d([0-9]{1,12})-r([1-9][0-9]{0,8})\Z")


def receipt(number, head, attempt, report, now, run_attempt):
    checked_sha(head)
    if (type(number) is not int or not 1 <= number <= 9999999999
            or type(attempt) is not int or not 0 <= attempt <= MAX_RETRIES
            or type(run_attempt) is not int or not 1 <= run_attempt <= 999999999):
        raise ValueError("Invalid queue identity")
    state, due = "terminal", 0
    # Only a verified inspection-stage provider pause is retryable. Never
    # infer acceptance or publication authorization from queue metadata.
    if (isinstance(report, dict) and report.get("head_sha") == head
            and report.get("stage") == "inspection" and report.get("status") == "blocked"
            and report.get("publication_authorized") is False
            and report.get("merge_authorized") is False
            and report.get("next_action") == "retry_after_provider_pause"
            and report.get("pause_reason") in PAUSES):
        checked_sha(report["base_sha"])
        state = "exhausted"
        if attempt < MAX_RETRIES:
            due = now + 900 * 2 ** attempt
            for key in ("rate_limit_reset_epoch", "retry_after_seconds"):
                value = report.get(key)
                if type(value) is int and 0 <= value <= 999999999999:
                    due = max(due, value + 60 if key == "rate_limit_reset_epoch" else now + value + 60)
            # No retry earlier than requested; very long instructions need
            # maintainer review rather than expiring silently in the queue.
            if due <= now + 7 * 86400:
                state = "deferred"
            else:
                due = 0
    name = f"intake-retry-v1-p{number}-h{head}-a{attempt}-s{state}-d{due}-r{run_attempt}"
    if not NAME.fullmatch(name):
        raise ValueError("Invalid receipt name")
    return name, {"pr": number, "head": head, "attempt": attempt, "state": state, "due": due}


def parse_artifact(artifact):
    match = NAME.fullmatch(artifact.get("name", ""))
    if not match or artifact.get("expired") is not False:
        return None
    number, head, attempt, state, due, run_attempt = match.groups()
    if ((state == "deferred") != (int(due) > 0) or
            (state == "deferred" and int(attempt) >= MAX_RETRIES)
            or (state == "claimed" and int(attempt) > MAX_RETRIES)):
        return None
    run = artifact.get("workflow_run")
    if not isinstance(run, dict) or type(run.get("id")) is not int or run["id"] < 1:
        return None
    created = artifact.get("created_at")
    if not isinstance(created, str) or type(artifact.get("id")) is not int:
        return None
    stamp = datetime.datetime.fromisoformat(created.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Invalid artifact time")
    return {"pr": int(number), "head": head, "attempt": int(attempt),
            "state": state, "due": int(due), "run": run["id"],
            "order": (stamp.timestamp(), artifact["id"]), "run_attempt": int(run_attempt)}


class API:
    def __init__(self):
        self.count = 0
        self.last_page = 1
        self.guard = SharedQuotaGuard()

    def __call__(self, path, fields=None):
        if not path.startswith(PREFIX + "/") or any(c in path for c in "\r\n?#\\"):
            raise ValueError("Unexpected queue API path")
        if self.count >= MAX_REQUESTS:
            raise ValueError("Queue API request budget exhausted")
        self.count += 1
        url = "https://api.github.com" + path
        if fields:
            url += "?" + urllib.parse.urlencode(fields)
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "awesome-agent-skills-intake-retry"})
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as response:
            self.guard.observe(response.headers)
            if path == PREFIX + "/pulls":
                self.last_page = 1
                for link in response.headers.get("Link", "").split(","):
                    match = re.search(r"[?&]page=([0-9]+)[^>]*>;\s*rel=\"last\"", link)
                    if match:
                        self.last_page = max(1, int(match.group(1)))
            raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError("Queue API response exceeds limit")
            return json.loads(raw)


def artifacts(api):
    seen = set()
    for page in range(1, MAX_PAGES + 1):
        data = api(PREFIX + "/actions/artifacts", {"page": page, "per_page": 100})
        rows = data["artifacts"]
        if not isinstance(rows, list) or len(rows) > 100:
            raise ValueError("Invalid artifact history")
        for item in rows:
            identity = item["id"]
            if identity in seen:
                raise ValueError("Artifact history changed during pagination")
            seen.add(identity)
            yield item
        if len(rows) < 100:
            if len(seen) != data["total_count"]:
                raise ValueError("Incomplete artifact history")
            return
    if len(seen) != data["total_count"]:
        raise ValueError("Artifact history exceeds scan limit")


def retry_due(row):
    if row["state"] == "deferred":
        return row["due"]
    if row["state"] == "claimed" and row["attempt"] < MAX_RETRIES:
        # A completed run with a durable claim but no terminal receipt has
        # consumed that attempt. Wait before a fresh read-only inspection.
        return int(row["order"][0]) + max(1800, 900 * 2 ** row["attempt"])
    return None


def plan(api, now, *, discover=False):
    workflows = {}
    for file in ("contributor-intake.yml", "contributor-retry.yml"):
        row = api(PREFIX + "/actions/workflows/" + file)
        if row["path"] != ".github/workflows/" + file or type(row["id"]) is not int:
            raise ValueError("Unexpected workflow identity")
        workflows[file] = row["id"]
    grouped = {}
    for artifact in artifacts(api):
        parsed = parse_artifact(artifact)
        if parsed:
            grouped.setdefault((parsed["pr"], parsed["head"]), []).append(parsed)
    checked_runs, live = {}, {}
    def trusted(row):
        rid = row["run"]
        if rid not in checked_runs:
            run = api(PREFIX + "/actions/runs/" + str(rid))
            same_repo = run.get("repository", {}).get("full_name", "").lower() == REPO
            event, workflow = run.get("event"), run.get("workflow_id")
            allowed = (workflow == workflows["contributor-intake.yml"] and
                       (event == "pull_request_target" or
                        (event == "workflow_dispatch" and run.get("head_branch") == "main"))) or (
                       workflow == workflows["contributor-retry.yml"] and
                       event in ("schedule", "workflow_dispatch") and run.get("head_branch") == "main")
            checked_runs[rid] = run if same_repo and allowed and run.get("id") == rid else None
        run = checked_runs[rid]
        if run is None or row["run_attempt"] > run.get("run_attempt", 0):
            return None
        return run

    # Filter by due time first; a terminal receipt suppresses earlier records,
    # while a completed claim can consume its attempt and recover after grace.
    eligible = []
    for key, rows in grouped.items():
        due = [value for row in rows if (value := retry_due(row)) is not None and value <= now]
        if due:
            eligible.append((min(due), key, rows))
    # Rotate a bounded window across due groups so stale/terminal history
    # cannot permanently crowd out later contributions. Each group uses at
    # most four run lookups and one live PR lookup (<=75 plus list calls).
    eligible.sort()
    group_limit = 9 if discover else MAX_GROUPS
    if len(eligible) > group_limit:
        start = ((now // 1800) * group_limit) % len(eligible)
        eligible = (eligible + eligible)[start:start + group_limit]
    chosen = []
    # Reserve one slot for new submissions even under continuous retry load.
    retry_limit = MAX_BATCH - 1 if discover else MAX_BATCH
    for _, (number, head), rows in eligible:
        if len(chosen) >= retry_limit:
            break
        latest = None
        for row in sorted(rows, key=lambda r: r["order"], reverse=True)[:MAX_PROVENANCE_ROWS]:
            run = trusted(row)
            if run is not None:
                latest = row if run.get("status") == "completed" else None
                break
        if latest is None:
            continue
        due = retry_due(latest)
        if due is None or due > now:
            continue
        if number not in live:
            live[number] = api(PREFIX + "/pulls/" + str(number))
        pr = live[number]
        if (pr.get("number") != number or pr.get("state") != "open"
            or pr["base"]["repo"]["full_name"].lower() != REPO
                    or pr["base"]["ref"] != "main" or pr["head"]["sha"] != head
                    or str(pr.get("head", {}).get("ref") or "").startswith("maintainer/")):
                continue
        chosen.append({"pr": number, "head": head, "attempt": latest["attempt"] + 1})
    if discover and len(chosen) < MAX_BATCH:
        # Rotate across open PR pages; never trust contributor code or titles.
        # A receipt suppresses discovery only after trusted run provenance.
        fields = {"state": "open", "base": "main", "sort": "created",
                  "direction": "asc", "per_page": 20, "page": 1}
        first = api(PREFIX + "/pulls", fields)
        if not isinstance(first, list) or len(first) > 20:
            raise ValueError("Invalid open PR listing")
        # Rotate across all pages reported by GitHub pagination.
        tick = now // 1800
        page_count = max(1, getattr(api, "last_page", 1))
        page = 1 + tick % page_count
        rows = first if page == 1 or len(first) < 20 else api(
            PREFIX + "/pulls", dict(fields, page=page))
        if not isinstance(rows, list) or len(rows) > 20:
            raise ValueError("Invalid discovery page")
        if not rows:
            rows = first
        if rows:
            # Advance within a page on each full traversal, independently
            # of the page index (avoids common-divisor starvation).
            offset = (tick // page_count) % len(rows)
            rows = rows[offset:] + rows[:offset]
        for pr in rows[:4]:
            if len(chosen) >= MAX_BATCH:
                break
            number = pr["number"]
            if (type(number) is not int or not 1 <= number <= 9999999999
                    or pr["state"] != "open" or pr["base"]["ref"] != "main"
                    or pr["base"]["repo"]["full_name"].lower() != REPO
                    or pr.get("draft") is not False
                    or str((pr.get("head") or {}).get("ref") or "").startswith("maintainer/")):
                continue
            head = checked_sha(pr["head"]["sha"])
            if any(item["pr"] == number for item in chosen):
                continue
            history = grouped.get((number, head), [])
            # Only verified provenance can suppress a fresh submission.
            if history:
                recent = sorted(history, key=lambda r: r["order"], reverse=True)
                if any(trusted(row) is not None for row in recent[:MAX_PROVENANCE_ROWS]):
                    continue
                if len(recent) > MAX_PROVENANCE_ROWS:
                    continue
            # Inspect the exact catalog delta in the trusted intake job.
            # A first-page file filter can silently miss supported large PRs.
            # Discovery is intentionally metadata-only; non-catalog PRs
            # receive a terminal boundary decision without upstream review.
            chosen.append({"pr": number, "head": head, "attempt": 0})
    return chosen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("record", "plan"))
    args = parser.parse_args()
    env = os.environ
    if env.get("GITHUB_REPOSITORY", "").lower() != REPO:
        raise ValueError("Unexpected repository")
    output = Path(env["GITHUB_OUTPUT"])
    if args.mode == "plan":
        if env.get("GITHUB_REF") != "refs/heads/main" or env.get("GITHUB_EVENT_NAME") not in ("schedule", "workflow_dispatch"):
            raise ValueError("Trusted main schedule required")
        chosen = plan(API(), int(time.time()), discover=True)
        with output.open("a", encoding="utf-8") as stream:
            stream.write("matrix=" + json.dumps({"include": chosen}, separators=(",", ":")) + "\n")
            stream.write("count=" + str(len(chosen)) + "\n")
        print(json.dumps({"retry_candidates": len(chosen), "merge_authorized": False}))
        return
    root = Path(env["RUNNER_TEMP"])
    path = root / "intake-decision.json"
    report = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    head = env.get("EXPECTED_HEAD") or (report or {}).get("head_sha") or env.get("HEAD_SHA")
    if not head:
        print("No exact submitted identity; no queue record created.")
        return
    name, data = receipt(int(env["PR_NUMBER"]), head, int(env.get("RETRY_ATTEMPT") or "0"),
                         report, int(time.time()), int(env["GITHUB_RUN_ATTEMPT"]))
    (root / "intake-queue-record.json").write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    with output.open("a", encoding="utf-8") as stream:
        stream.write("name=" + name + "\n")


if __name__ == "__main__":
    main()
