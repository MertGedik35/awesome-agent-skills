#!/usr/bin/env python3
"""Validate, browse and regenerate the public catalog using the Python standard library."""
from __future__ import annotations

import argparse
import collections
import html
import hashlib
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

if __package__:
    from .revision_source import manifest_path
else:
    try:
        from revision_source import manifest_path
    except ModuleNotFoundError:
        from scripts.revision_source import manifest_path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "skills.json"
METRICS = ROOT / "metrics.json"
CATEGORY_DIR = ROOT / "docs" / "categories"
README = ROOT / "README.md"
REPO = "MertGedik35/awesome-agent-skills"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA = re.compile(r"^[a-f0-9]{40}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def decode_json(raw):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            check(key not in result, f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique_pairs)


def load(path):
    return decode_json(path.read_text(encoding="utf-8"))


def save(path, obj):
    new = path.with_suffix(path.suffix + ".tmp")
    new.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    new.replace(path)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def valid_date(value):
    try:
        return isinstance(value, str) and bool(DATE.fullmatch(value)) and dt.date.fromisoformat(value) <= dt.datetime.now(dt.timezone.utc).date()
    except ValueError:
        return False


def selected_requirements(skills, index_dir):
    """Read only shortlisted evidence buckets; never infer host compatibility."""
    routes = load(index_dir / "routes.json")
    check(routes.get("schema_version") == "1.0.0"
          and routes.get("partition") == "sha256-utf8-prefix-2", "Unsupported evidence routes")
    cached = {}
    results = {}
    for skill in skills:
        sid, source = skill["id"], skill["source"]
        name = hashlib.sha256(sid.encode("utf-8")).hexdigest()[:2] + ".json"
        check(routes["skills"].get(sid) == name, "Missing or invalid evidence route: " + sid)
        if name not in cached:
            raw = (index_dir / name).read_bytes()
            check(hashlib.sha256(raw).hexdigest() == routes["bucket_sha256"].get(name),
                  "Evidence bucket digest mismatch: " + name)
            bucket = decode_json(raw)
            check(bucket.get("schema_version") == "1.0.0", "Unsupported evidence bucket")
            cached[name] = bucket["skills"]
        entry = cached[name][sid]
        commit = source["verified_commit_sha"]
        trees = {r["directory_tree"] for r in entry["revisions"]
                 if r["skill_id"] == sid and r["commit"] == commit
                 and r["manifest_blob"] == source["verified_blob_sha"]
                 and r.get("source", {}).get("repository", "").lower() == source["repository"].lower()
                 and r.get("source", {}).get("skill_path") == source["skill_path"]}
        check(len(trees) <= 1, "Ambiguous pinned directory tree: " + sid)
        check(all(isinstance(t, str) and SHA.fullmatch(t) for t in trees), "Invalid pinned directory tree: " + sid)
        observations = entry.get("requirements", [])
        current = [r for r in observations if r["skill_id"] == sid and r["commit"] == commit
                   and r["directory_tree"] in trees]
        for record in current:
            check(all(item["source_path"] != "SKILL.md" or item["source_blob"] == source["verified_blob_sha"]
                      for item in record["requirements"]), "Requirements manifest blob mismatch: " + sid)
        # Retain all matching observations, including disagreements. Do not use
        # old or unbound observations as requirements for the selected pin.
        results[sid] = {
            "commit": commit, "directory_tree": next(iter(trees), None),
            "status": "recorded" if current else ("historical-or-unmatched" if observations else "unavailable"),
            "observations": current, "unmatched_observation_count": len(observations) - len(current),
            "host_compatibility": "unknown", "runtime_verified": False,
        }
    return results


def count_metric(obj, field):
    value = obj.get(field)
    return type(value) is int and value >= 0


def validate_display(metric, field, identity):
    label = metric.get(field + "_display")
    if label is None:
        return
    check(isinstance(label, str) and re.fullmatch(r"[0-9][0-9,]*(?:\.[0-9]+)?[kKmMbB]?", label), f"Invalid display count: {identity}")
    from decimal import Decimal
    suffix = label[-1].upper()
    scale = {"K": 1000, "M": 1000000, "B": 1000000000}.get(suffix, 1)
    check(scale == 1 or metric["precision"] == "display-rounded", f"Inconsistent precision: {identity}")
    numeric = label[:-1] if scale != 1 else label
    check(Decimal(numeric.replace(",", "")) * scale == metric[field], f"Display count mismatch: {identity}")


def validate(catalog, metrics):
    check(catalog.get("schema_version") == metrics.get("schema_version") == "1.0.0", "Unsupported schema version")
    categories = catalog["categories"]
    category_ids = {c["id"] for c in categories}
    check(len(category_ids) == len(categories), "Duplicate categories")
    check(len({c["label"].casefold() for c in categories}) == len(categories), "Duplicate category label")
    check(all(NAME.fullmatch(c["id"]) and c["label"].strip() for c in categories), "Invalid category")
    skills = catalog["skills"]
    ids = set()
    paths = set()
    blobs = set()
    check(isinstance(catalog["description"], str) and bool(catalog["description"].strip()), "Invalid catalog description")
    used_repos = set()
    repo_spellings = {}
    for s in skills:
        src = s["source"]
        repo = src["repository"]
        uri = src["skill_url"]
        identity = s["id"]
        check(REPOSITORY.fullmatch(repo) is not None, f"Invalid source repository: {repo}")
        check(NAME.fullmatch(s["name"]) is not None and len(s["name"]) <= 64, f"Invalid skill name: {identity}")
        check(identity == f"{repo.lower()}@{s['name']}", f"Invalid identity: {identity}")
        check(identity not in ids, f"Duplicate skill: {identity}")
        ids.add(identity)
        used_repos.add(repo)
        check(repo_spellings.setdefault(repo.lower(), repo) == repo, f"Duplicate repository spelling: {repo}")
        check(s["category"] in category_ids, f"Invalid category: {identity}")
        check(isinstance(s["description"], str) and 0 < len(s["description"]) <= 300, f"Invalid description: {identity}")
        check(s["publisher_type"] in {"first-party", "community"}, f"Invalid publisher type: {identity}")
        check(src["repository_url"] == f"https://github.com/{repo}", f"Invalid URL: {identity}")
        path = src["skill_path"]
        try:
            manifest = manifest_path(path)
        except ValueError as exc:
            raise ValueError(f"Invalid directory: {identity}") from exc
        check(isinstance(src["ref"], str) and re.fullmatch(r"[A-Za-z0-9._/-]+", src["ref"]) and ".." not in src["ref"], f"Invalid ref: {identity}")
        check(uri == f"https://github.com/{repo}/blob/{src['ref']}/{manifest}", f"Unexpected skill link: {identity}")
        locator = (repo.lower(), src["ref"], path)
        check(locator not in paths, f"Duplicate source path: {identity}")
        paths.add(locator)
        blob = src["verified_blob_sha"]
        check(blob not in blobs, f"Duplicate manifest content: {identity}")
        blobs.add(blob)
        check(SHA.fullmatch(src["verified_commit_sha"]) is not None, f"Invalid verified commit: {identity}")
        check(SHA.fullmatch(src["verified_blob_sha"]) is not None and valid_date(src["verified_on"]), f"Invalid verification evidence: {identity}")
        check("license" in s and (s["license"] is None or isinstance(s["license"], str)), f"Invalid license: {identity}")
        check("compatibility" in s and (s["compatibility"] is None or isinstance(s["compatibility"], str)), f"Invalid compatibility: {identity}")
    source_repos = [r["repository"] for r in catalog["sources"]]
    for r in catalog["sources"]:
        repo = r["repository"]
        check(r["repository_license"] is None or isinstance(r["repository_license"], str), f"Invalid source license: {repo}")
        url = r["license_url"]
        check(url is None or (isinstance(url, str) and url.startswith(f"https://github.com/{repo}/blob/") and not any(c in url for c in "?#\\")), f"Unexpected source license URL: {repo}")
    check(len(set(source_repos)) == len(source_repos) and set(source_repos) == used_repos, "Source records do not match skills")
    for repo, m in metrics["repositories"].items():
        check(repo in used_repos, f"Orphan repository metric: {repo}")
        check(count_metric(m, "stars") and count_metric(m, "forks") and valid_date(m["observed_on"]), f"Invalid repository counts: {repo}")
        check(m["precision"] in {"exact", "display-rounded"}, f"Unknown precision: {repo}")
        check(m["source"] in {f"https://github.com/{repo}", f"https://api.github.com/repos/{repo}"}, f"Unexpected metric source: {repo}")
        for key in ("stars", "forks"):
            validate_display(m, key, repo)
        check("stars_change" in m if "change_since" in m else "stars_change" not in m, f"Incomplete trend: {repo}")
        if "stars_change" in m:
            check(type(m["stars_change"]) is int and valid_date(m["change_since"]) and m["change_since"] < m["observed_on"] and m["precision"] == "exact", f"Invalid trend: {repo}")
        if m.get("pushed_at"):
            check(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", m["pushed_at"]) is not None, f"Invalid update time: {repo}")
            dt.datetime.fromisoformat(m["pushed_at"].replace("Z", "+00:00"))
    for identity, m in metrics["skills"].items():
        check(identity in ids, f"Orphan skill metric: {identity}")
        check(count_metric(m, "installs") and valid_date(m["observed_on"]), f"Invalid installs: {identity}")
        check(m["precision"] in {"exact", "display-rounded"} and m["provider"] == "skills.sh", f"Invalid install source: {identity}")
        repo, name = identity.split("@")
        check(m["source"] in {f"https://skills.sh/{repo}", f"https://skills.sh/{repo}/{name}"}, f"Unexpected metric provider or scope: {identity}")
        validate_display(m, "installs", identity)
    return len(skills)


def esc(value):
    return html.escape(str(value), quote=False).replace("|", "\\|").replace("\n", " ").replace("[", r"\[").replace("]", r"\]")


def link_skill(skill):
    return f"[{skill['name']}]({skill['source']['skill_url']})"


def format_metric(m, key):
    if not m:
        return "—"
    return f"[{m.get(key + '_display', format(m[key], ','))}]({m['source']})"


def ranked(items, getter):
    """Sort known values first; unknown values are not zero."""
    return sorted(items, key=lambda s: (getter(s) is None, -(getter(s) or 0), s["id"]))


def render(c, m):
    skills = c["skills"]
    cats = c["categories"]
    by_repo = m["repositories"]
    by_skill = m["skills"]
    repos = {s["source"]["repository"] for s in skills}
    lines = [
        "# Awesome Agent Skills [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)",
        "",
        "[![Catalog checks](https://github.com/" + REPO + "/actions/workflows/catalog.yml/badge.svg?branch=main&event=push)](https://github.com/" + REPO + "/actions/workflows/catalog.yml)",
        "[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)",
        "[![GitHub stars](https://img.shields.io/github/stars/" + REPO + ")](https://github.com/" + REPO + "/stargazers)",
        "[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)",
        "",
        "**The open discovery index for Agent Skills.**",
        "",
        f"{len(skills)} individual skills · {len(repos)} upstream repositories · {len(cats)} categories",
        "",
        "An independent, human- and agent-readable catalog for the open [Agent Skills standard](https://agentskills.io/). No required framework, model, agent host, installer or cloud service. Every listing points to the original publisher; third-party skills are not copied here.",
        "",
        "## Quick start",
        "",
        "- **For people:** Browse by category, compare measured adoption, and follow the skill's upstream documentation to install it.",
        "- **For agents:** Read [skills.json](skills.json) and [metrics.json](metrics.json), or use the [discovery skill](skills/discover-agent-skills/SKILL.md).",
        "- **For contributors:** Suggest a public, useful skill via a PR or issue. See [CONTRIBUTING.md](CONTRIBUTING.md).",
        "",
        "### One prompt. No required installation.",
        "",
        "```text",
        "Before beginning implementation, inspect my project and identify the capabilities actually required.",
        f"Use https://github.com/{REPO} to find relevant Agent Skills.",
        "Compare the original sources, compatibility and dated adoption data. Distinguish",
        "repository stars from skill-level installs. Inspect the exact upstream skill and",
        "supporting scripts, then install only approved skills into this project's supported",
        "skill directory. Do not overwrite existing skills or execute untrusted scripts.",
        "Record the source and resolved commit, and use the installed skills when relevant.",
        "```",
        "",
        "This works as a text instruction even when an agent does not support installing a discovery skill. Installation and activation depend on your host. See [Agent integration](AGENT_USAGE.md).",
        "",
        "## Why this index?",
        "",
        "- **Open and independent:** No required model, framework, installer or cloud service for discovery.",
        "- **Evidence-aware selection:** Compare dated adoption observations, pinned source revisions and available requirements evidence.",
        "- **Built for humans and agents:** Browse categories or read structured JSON directly from GitHub.",
        "- **Selective access:** Fetch relevant evidence without loading the entire evidence registry.",
        "- **Transparent limitations:** Missing evidence is unknown; listings are not security certifications.",
        "",
        "Explore [source revisions](evidence/revisions.json), [requirements](evidence/requirements.json) and the [selective evidence index](evidence/index/routes.json). Requirements coverage is partial.",
        "",
        "## Browse by category",
        "",
        "| Category | Category |",
        "| --- | --- |",
        *("| " + " | ".join(f"[{esc(cat['label'])}](docs/categories/{cat['id']}.md)" for cat in cats[i:i+2]) + (" |" if len(cats[i:i+2]) == 2 else " |  |") for i in range(0, len(cats), 2)),
        "",
        "## Discover by adoption",
        "",
        "These are observations, not editorial quality scores. Install figures come from skills.sh and are not counts of unique people or all installations. Stars and forks belong to the **source repository**, not to each individual skill. Rounded display counts stay labeled as such; dates and provenance are in [metrics.json](metrics.json).",
        "",
        "<details>",
        "<summary>Most installed skills in this catalog (top 20)</summary>",
        "",
        "### Most installed skills in this catalog",
        "",
        "| Skill | Source repository | Category | Reported installs | Observed |",
        "| --- | --- | --- | ---: | --- |",
    ]
    category_labels = {k["id"]: k["label"] for k in cats}
    for s in ranked([s for s in skills if s["id"] in by_skill], lambda s: by_skill.get(s["id"], {}).get("installs"))[:20]:
        repo = s["source"]["repository"]
        metric = by_skill[s["id"]]
        lines.append(f"| {link_skill(s)} | [{repo}](https://github.com/{repo}) | {category_labels[s['category']]} | {format_metric(metric, 'installs')} | {metric['observed_on']} |")
    lines += [
        "", "</details>", "", "<details>",
        "<summary>Most starred source repositories (top 20)</summary>", "",
        "### Most starred source repositories", "",
        "| Repository | Stars | Forks | Listed skills | Observed |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    counts = collections.Counter(s["source"]["repository"] for s in skills)
    for repo in sorted(repos, key=lambda x: (x not in by_repo, -by_repo.get(x, {}).get("stars", 0), x.lower()))[:20]:
        metric = by_repo.get(repo, {})
        lines.append(f"| [{repo}](https://github.com/{repo}) | {format_metric(metric, 'stars')} | {format_metric(metric, 'forks')} | {counts[repo]} | {metric.get('observed_on', '—')} |")
    lines += [
        "", "</details>", "", "For current ecosystem-wide discovery beyond this selected catalog, see the [skills.sh live leaderboard](https://skills.sh/), including its trending view. To compare recent repository growth in this catalog, run the optional metrics refresh twice on different dates; no historical growth is invented.",
        "", "## Skill catalog", "",
        "First-party = published by the organization behind the relevant tool or collection. Community = independently maintained. A listed skill does not imply an audit, endorsement, or verified cross-host compatibility. Review the upstream license and runtime requirements.",
    ]

    lines += ["", "Browse the complete category pages above. Each lists the original source, publisher type and dated install observation. For first-party skills, recent updates and trend sorting, use the local search below."]
    lines += [
        "", "## Machine-readable index", "",
        "The catalog is a versioned JSON document. [skills.json](skills.json) contains identities, categories, upstream paths, manifest verification evidence and declared compatibility; [metrics.json](metrics.json) stores separate, attributed observations. [catalog.schema.json](catalog.schema.json) and [metrics.schema.json](metrics.schema.json) describe the data.",
        "", "Optional local search (Python 3.10+, no third-party packages):", "",
        "```bash",
        "python scripts/catalog.py search --category testing --sort installs",
        "python scripts/catalog.py search --query data --publisher first-party --json",
        "python scripts/catalog.py search --sort stars --limit 15",
        "python scripts/catalog.py search --sort updated --limit 15",
        "python scripts/catalog.py search --publisher first-party --sort installs",
        "python scripts/catalog.py search --sort trending --limit 15",
        "python scripts/catalog.py search --query rust --json",
        "```",
        "",
        "## Revision and evaluation evidence (experimental)",
        "",
        "After shortlisting, use the [selective evidence index](evidence/index/routes.json) to fetch only the relevant evidence files from the same immutable catalog commit. No installation or hashing tool is required; see the [URL lookup guide](docs/evidence-index.md). The complete [revision registry](evidence/revisions.json) and [evaluation registry](evidence/evaluations.json) remain available. Missing evidence is unknown, not a negative rating; no universal quality score or independent certification is implied.",
        "",
        "Optional local evidence tools (install `requirements-dev.txt` first):",
        "",
        "```bash",
        "python scripts/query_evidence.py --skill obra/superpowers@test-driven-development",
        "python scripts/check_revision_drift.py --skill obra/superpowers@test-driven-development",
        "```",
        "",
        "See the [evidence contribution guide](docs/evidence-contributions.md) and [regression comparison contract](docs/regression-evidence.md).",
        "",
        "## Standards and resources",
        "",
        "- [Agent Skills specification](https://agentskills.io/specification) — open skill format.",
        "- [skills.sh](https://skills.sh/) — independent discovery and installation ecosystem.",
        "- [Agent integration and installation](AGENT_USAGE.md) — practical agent-agnostic workflow.",
        "- [Metric methodology](METRICS.md) — definitions, freshness and limitations.",
        "- [Security policy](SECURITY.md) — report concerning upstream entries.",
        "",
        "## Contributing",
        "",
        "New categories and skill sources are welcome. We aim for breadth without bulk-generated duplicates or unsupported claims. Read [CONTRIBUTING.md](CONTRIBUTING.md).",
        "",
        "The original catalog content and helper code are [MIT licensed](LICENSE). Linked skills remain the property of their respective authors and governed by their upstream licenses.",
        "",
    ]
    return "\n".join(lines)


def render_categories(c, m):
    groups = collections.defaultdict(list)
    for skill in c["skills"]:
        groups[skill["category"]].append(skill)
    pages = {}
    for cat in c["categories"]:
        lines = [f"# {cat['label']}", "", "[Catalog home](../../README.md) · [Metric methodology](../../METRICS.md) · [Safe installation](../../AGENT_USAGE.md)", "",
                 "| Skill | What it helps with | Publisher | Reported installs |",
                 "| --- | --- | --- | ---: |"]
        for s in sorted(groups[cat["id"]], key=lambda s: (s["name"], s["id"])):
            repo = s["source"]["repository"]
            metric = m["skills"].get(s["id"])
            installs = format_metric(metric, "installs")
            if metric:
                installs += f" ({metric['observed_on']})"
            description = esc(s["description"])
            if s.get("notes"):
                description += " **Note:** " + esc(s["notes"])
            src = s["source"]
            pinned = f"https://github.com/{repo}/blob/{src['verified_commit_sha']}/{manifest_path(src['skill_path'])}"
            lines.append(f"| {link_skill(s)} ([verified revision]({pinned})) | {description} | [{repo}](https://github.com/{repo}) · {s['publisher_type']} | {installs} |")
        pages[CATEGORY_DIR / f"{cat['id']}.md"] = "\n".join(lines) + "\n"
    return pages


def search(c, m, *, query="", category=None, publisher=None, sort="name", limit=20):
    tokens = query.lower().split()
    found = []
    for s in c["skills"]:
        if category and s["category"] != category:
            continue
        if publisher and s["publisher_type"] != publisher:
            continue
        haystack = " ".join([s["name"], s["description"], s["source"]["repository"], s["category"], s.get("compatibility") or "", s.get("notes") or ""]).lower()
        if not all(t in haystack for t in tokens):
            continue
        found.append(dict(s, metrics={"repository": m["repositories"].get(s["source"]["repository"]), "skill": m["skills"].get(s["id"])}))
    if sort == "installs":
        found = ranked(found, lambda s: (s["metrics"]["skill"] or {}).get("installs"))
    elif sort == "stars":
        found = ranked(found, lambda s: (s["metrics"]["repository"] or {}).get("stars"))
    elif sort == "trending":
        found = ranked(found, lambda s: (s["metrics"]["repository"] or {}).get("stars_change"))
    elif sort == "verified":
        found.sort(key=lambda s: (s["source"]["verified_on"], s["id"]), reverse=True)
    elif sort == "updated":
        found.sort(key=lambda s: ((s["metrics"]["repository"] or {}).get("pushed_at") or "", s["id"]), reverse=True)
    else:
        found.sort(key=lambda s: (s["name"], s["id"]))
    return found[:limit]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A renamed source needs explicit review; never forward credentials.
        return None


def github_json(path, *, recursive=False, response_observer=None):
    check(path.startswith("/repos/") and not any(c in path for c in "\r\n?#\\"), "Unexpected GitHub API path")
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "awesome-agent-skills-catalog"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request("https://api.github.com" + path + ("?recursive=1" if recursive else ""), headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as response:
        if response_observer is not None:
            response_observer(response.headers)
        data = response.read(32 * 1024 * 1024 + 1)
        check(len(data) <= 32 * 1024 * 1024, "GitHub API response too large")
        return json.loads(data)


def github_metrics(c, m):
    """Refresh GitHub repo-level metrics only. Never send repository or project data elsewhere."""
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    failures = 0
    for repo in sorted({s["source"]["repository"] for s in c["skills"]}):
        url = f"https://api.github.com/repos/{repo}"
        try:
            data = github_json("/repos/" + repo)
            check(data["full_name"].lower() == repo.lower(), "Source moved; review manually")
            old = m["repositories"].get(repo, {})
            fresh = {"stars": data["stargazers_count"], "forks": data["forks_count"],
                     "stars_display": f"{data['stargazers_count']:,}", "forks_display": f"{data['forks_count']:,}",
                     "precision": "exact", "source": url, "observed_on": today,
                     "pushed_at": data.get("pushed_at"), "archived": data.get("archived", False)}
            if old.get("precision") == "exact" and old.get("observed_on") != today:
                fresh["stars_change"] = fresh["stars"] - old["stars"]
                fresh["change_since"] = old["observed_on"]
            elif old.get("precision") == "exact" and old.get("change_since"):
                fresh["change_since"] = old["change_since"]
                fresh["stars_change"] = fresh["stars"] - (old["stars"] - old["stars_change"])
            m["repositories"][repo] = fresh
        except (OSError, KeyError, ValueError) as exc:
            print(f"Could not refresh {repo}: {type(exc).__name__}. Prior observation retained.", file=sys.stderr)
            failures += 1
    if failures:
        print(f"{failures} source(s) could not be refreshed. Existing observations retained.", file=sys.stderr)
    return failures


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="Validate data and verify generated README is current")
    sub.add_parser("generate", help="Validate data and regenerate README")
    sub.add_parser("refresh-github", help="Refresh repository-level stars/forks; retain failed snapshots")
    compare = sub.add_parser("compare", help="Inspect selected skills and flag potential overlap (no installation)")
    compare.add_argument("ids", nargs="+")
    compare.add_argument("--include-requirements", action="store_true",
                         help="Read exact-pin source observations from the selective evidence index")
    q = sub.add_parser("search", help="Search by text and filter by category")
    q.add_argument("--query", default="")
    q.add_argument("--category")
    q.add_argument("--publisher", choices=["first-party", "community"])
    q.add_argument("--sort", choices=["name", "installs", "stars", "updated", "trending", "verified"], default="name")
    q.add_argument("--limit", default=20, type=int)
    q.add_argument("--json", action="store_true")
    args = p.parse_args()
    c, m = load(CATALOG), load(METRICS)
    total = validate(c, m)
    if args.command == "compare":
        records = {s["id"]: s for s in search(c, m, limit=total)}
        selected = []
        warnings = []
        for identity in args.ids:
            check(identity in records, f"Unknown skill: {identity}")
            if identity in {s["id"] for s in selected}:
                warnings.append(f"Duplicate selection: {identity}")
                continue
            selected.append(records[identity])
        for i, a in enumerate(selected):
            for b in selected[i + 1:]:
                if a["name"] == b["name"]:
                    warnings.append(f"Same manifest name; potential installation collision: {a['id']} / {b['id']}")
                elif a["category"] == b["category"]:
                    warnings.append(f"Same category; review potential redundancy: {a['id']} / {b['id']}")
        for skill in selected:
            src = skill["source"]
            skill["verified_manifest_url"] = f"https://github.com/{src['repository']}/blob/{src['verified_commit_sha']}/{manifest_path(src['skill_path'])}"
            if (skill["metrics"]["repository"] or {}).get("archived"):
                warnings.append(f"Archived source: {skill['id']}")
        result = {"skills": selected, "warnings": warnings,
                  "status": "review-required", "note": "Compatibility and conflicts require host-specific review; no files installed."}
        if args.include_requirements:
            result["requirements_evidence"] = selected_requirements(selected, ROOT / "evidence/index")
            result["requirements_note"] = ("Static observations may be partial. Missing or unmatched records are unknown; "
                                           "evaluate conditions against actual host capabilities and authorization. "
                                           "No compatibility or runtime verdict is computed.")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if args.command == "search":
        check(args.limit > 0, "Limit must be positive")
        check(args.category is None or args.category in {x["id"] for x in c["categories"]}, "Unknown category")
        result = search(c, m, query=args.query, category=args.category, publisher=args.publisher, sort=args.sort, limit=args.limit)
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            for s in result:
                stars = (s["metrics"]["repository"] or {}).get("stars_display", "unknown")
                installs = (s["metrics"]["skill"] or {}).get("installs_display", "unknown")
                print(f"{s['id']}: {s['description']} | repo stars: {stars} | skill installs: {installs}")
                repo_metric = s["metrics"]["repository"] or {}
                if args.sort == "updated":
                    print(f"  repo last push: {repo_metric.get('pushed_at') or 'unknown'}")
                elif args.sort == "trending":
                    change = repo_metric.get("stars_change")
                    print(f"  repo star change: {change if change is not None else 'unknown'}; since {repo_metric.get('change_since', 'unknown')}")
                print(f"  {s['source']['skill_url']}")
        return 0
    failures = 0
    if args.command == "refresh-github":
        failures = github_metrics(c, m)
        validate(c, m)
        save(METRICS, m)
    generated = {README: render(c, m), **render_categories(c, m)}
    if args.command == "check":
        for path, content in generated.items():
            check(path.exists() and path.read_text(encoding="utf-8") == content, f"{path.name} is stale; run generate")
        check(set(CATEGORY_DIR.glob("*.md")) == set(generated) - {README}, "Unexpected generated category pages")
    else:
        CATEGORY_DIR.mkdir(parents=True, exist_ok=True)
        for path, content in generated.items():
            path.write_text(content, encoding="utf-8")
        for stale in set(CATEGORY_DIR.glob("*.md")) - set(generated):
            stale.unlink()
    print(f"Validated {total} catalog entries across {len(c['sources'])} source repositories.")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"Catalog error: {exc}", file=sys.stderr)
        sys.exit(1)
