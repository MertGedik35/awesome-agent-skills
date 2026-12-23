"""Plan read-only reinspection of versioned maintainer drafts after base drift."""
import json
import os
import re

from .intake_publication import maintainer_branch
from .intake_workflow_publish import REPO, OWNER
from .revision_source import checked_sha

FAMILY = re.compile(r"maintainer/intake-([1-9][0-9]{0,9})-")
HEADER = re.compile(
    r"Maintainer-prepared candidate for original PR #([1-9][0-9]{0,9})\.\n\n"
    r"Original head: `([0-9a-f]{40})`\nApproved base: `([0-9a-f]{40})`\n"
    r"Candidate: `([0-9a-f]{40})`\n")


def local(side):
    return (side.get("repo") or {}).get("full_name", "").casefold() == REPO


def stale(pr, number, head, base):
    match = HEADER.match(pr.get("body") or "")
    if not match:
        return False
    source, submitted, old, candidate = match.groups()
    return (int(source) == number and submitted == head and old != base
            and pr["number"] != number and pr["draft"] is True
            and pr["user"]["login"].casefold() in (OWNER, "github-actions[bot]")
            and pr.get("merged_at", True) is None
            and local(pr["head"]) and local(pr["base"]) and pr["base"]["ref"] == "main"
            and pr["head"]["ref"] == maintainer_branch(number, head, old)
            and pr["head"]["sha"] == candidate)


def plan(rows, base, include_closed=False):
    checked_sha(base)
    originals, families = {}, {}
    for pr in rows:
        match = FAMILY.match(pr["head"]["ref"])
        if match and local(pr["head"]):
            families.setdefault(int(match[1]), []).append(pr)
        elif pr["state"] == "open" and local(pr["base"]) and pr["base"]["ref"] == "main":
            originals[pr["number"]] = pr
    result = []
    for number in sorted(families.keys() & originals.keys()):
        group = families[number]
        if any(p.get("merged_at", True) is not None for p in group):
            continue
        active = [p for p in group if p["state"] == "open"]
        if not active and include_closed:
            active = [max(group, key=lambda p: p["number"])]
        head = checked_sha(originals[number]["head"]["sha"])
        if len(active) == 1 and stale(active[0], number, head, base):
            result.append(dict(pr=number, head=head, previous=active[0]["number"]))
    if len(result) > 20:
        raise ValueError("Refresh batch exceeds 20 originals; inspect manually")
    return result


def main():
    from .intake_review_candidate import history
    from .intake_github import current_main
    base = current_main(REPO)
    if base != os.environ["GITHUB_SHA"]:
        raise ValueError("Superseded main")
    rows = plan(history(), base, os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        print("count=" + str(len(rows)), file=stream)
        print("matrix=" + json.dumps({"include": rows}), file=stream)
    print(json.dumps(rows))


if __name__ == "__main__":
    main()
