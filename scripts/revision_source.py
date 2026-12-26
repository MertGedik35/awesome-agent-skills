"""Resolve a skill subtree at an explicit immutable GitHub commit."""
import re
from urllib.parse import quote

SHA = re.compile(r"[0-9a-f]{40}")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def checked_sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError("Invalid Git object SHA")
    return value


def skill_path_parts(skill_path):
    """Return canonical directory components; only "." denotes the repository root."""
    if skill_path == ".":
        return []
    if (not isinstance(skill_path, str)
            or any(part in ("", ".", "..") or not re.fullmatch(r"[A-Za-z0-9_.-]+", part)
                   for part in skill_path.split("/"))):
        raise ValueError("Invalid skill path")
    return skill_path.split("/")


def manifest_path(skill_path):
    return "/".join(skill_path_parts(skill_path) + ["SKILL.md"])


def source_location(repository, skill_path):
    """Validate coordinates; GitHub repository names are case-insensitive, paths are not."""
    if (not isinstance(repository, str) or not REPO.fullmatch(repository)
            or any(part in (".", "..") for part in repository.split("/"))):
        raise ValueError("Invalid repository or skill path")
    skill_path_parts(skill_path)
    return repository.lower(), skill_path


def resolve_revision(source, github_json):
    return _resolve(source, github_json, source['verified_commit_sha'], source['verified_blob_sha'])


def resolve_ref(source, github_json):
    repo, _ = source_location(source["repository"], source["skill_path"])
    ref = source["ref"]
    if (not isinstance(ref, str) or not ref or any(c in ref for c in "\r\n\x00\\")
            or any(p in ("", ".", "..") for p in ref.split("/"))):
        raise ValueError("Invalid ref")
    obj = github_json("/repos/" + repo + "/commits/" + quote(ref, safe=""))
    return checked_sha(obj["sha"])


def resolve_at_commit(source, github_json, commit):
    return _resolve(source, github_json, commit, None)


def resolve_current(source, github_json):
    return resolve_at_commit(source, github_json, resolve_ref(source, github_json))


def _resolve(source, github_json, commit, expected_blob):
    repo, skill_path = source_location(source["repository"], source["skill_path"])
    path = skill_path_parts(skill_path)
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
