"""Bind a maintainer decision to a single live PR and publication destination."""
from .intake_approval import approval_payload, digest
from .revision_source import source_location, checked_sha


def bound_approval(report, files, repository, number, metadata, route):
    repo, _ = source_location(repository, "metadata")
    fork, _ = source_location(metadata["fork_repository"], "metadata")
    if type(number) is not int or number < 1:
        raise ValueError("Invalid PR")
    if route not in ("fork", "maintainer"):
        raise ValueError("Invalid publication route")
    for key in ("base_sha", "head_sha"):
        if checked_sha(metadata[key]) != checked_sha(report[key]):
            raise ValueError("Stale approval context")
    branch = metadata["fork_branch"]
    if not isinstance(branch, str) or not branch or any(ord(c) < 32 for c in branch):
        raise ValueError("Invalid fork branch")
    if route == "fork" and metadata.get("maintainer_can_modify") is not True:
        raise ValueError("Fork modification not authorized")
    return digest({"approval": approval_payload(report, files), "repository": repo,
                   "pr": number, "fork": fork, "branch": branch, "route": route})
