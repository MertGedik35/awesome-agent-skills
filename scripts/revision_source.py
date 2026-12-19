"""Resolve a skill subtree at an explicit immutable GitHub commit."""
import re
from urllib.parse import quote

SHA = re.compile(r"[0-9a-f]{40}")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def checked_sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError("Invalid Git object SHA")
    return value


def resolve_revision(source, github_json):
    return _resolve(source, github_json, source['verified_commit_sha'], source['verified_blob_sha'])


def resolve_current(source, github_json):
    repo = source['repository']
    if not REPO.fullmatch(repo) or any(p in ('.', '..') for p in repo.split('/')):
        raise ValueError('Invalid repository')
    ref = source['ref']
    if not isinstance(ref, str) or not ref or any(p in ('', '.', '..') for p in ref.split('/')):
        raise ValueError('Invalid ref')
    obj = github_json('/repos/' + repo + '/commits/' + quote(ref, safe=''))
    return _resolve(source, github_json, checked_sha(obj['sha']), None)


def _resolve(source, github_json, commit, expected_blob):
    repo = source["repository"]
    path = source["skill_path"].split("/")
    if not REPO.fullmatch(repo) or any(p in ("", ".", "..") for p in repo.split("/") + path):
        raise ValueError("Invalid repository or skill path")
    commit = checked_sha(commit)
    base = "/repos/" + repo
    obj = github_json(base + "/git/commits/" + commit)
    if obj["sha"] != commit:
        raise ValueError("Commit identity mismatch")
    tree = checked_sha(obj["tree"]["sha"])
    for index, name in enumerate(path + ["SKILL.md"]):
        data = github_json(base + "/git/trees/" + tree)
        if data.get("truncated") or data["sha"] != tree:
            raise ValueError("Incomplete or mismatched tree")
        matches = [entry for entry in data["tree"] if entry["path"] == name]
        if len(matches) != 1:
            raise ValueError("Missing or ambiguous path: " + name)
        entry = matches[0]
        if index < len(path) and entry["type"] == "tree" and entry["mode"] == "040000":
            tree = checked_sha(entry["sha"])
        elif index == len(path) and entry["type"] == "blob" and entry["mode"] in ("100644", "100755"):
            blob = checked_sha(entry["sha"])
            if expected_blob is not None and blob != expected_blob:
                raise ValueError("Manifest identity mismatch")
            return commit, blob, tree
        else:
            raise ValueError("Unexpected Git object type")
    raise ValueError("Missing manifest")
