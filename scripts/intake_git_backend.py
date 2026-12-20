"""Local Git publication backend for an explicitly trusted maintainer checkout.

Remote names and repository bindings must be configured by the maintainer.
No shell invocation or upstream checkout is used. Ref leases enforce exact expected state.
"""
import os
import subprocess
import tempfile
from pathlib import Path
from .revision_source import checked_sha


class GitBackend:
    def __init__(self, checkout, identities, remote_for, maintainer_remote):
        self.checkout = Path(checkout).resolve()
        self.identities = identities
        self.remote_for = remote_for
        self.maintainer_remote = maintainer_remote

    def git(self, *args, data=None, index=None):
        env = dict(os.environ)
        if index is not None:
            env["GIT_INDEX_FILE"] = str(index)
        return subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", *args],
            cwd=self.checkout, env=env, input=data, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, check=True, timeout=60).stdout.decode("ascii").strip()

    def current_pr_identities(self, number):
        return self.identities(number)

    def stage_commit(self, *, parent, files):
        checked_sha(parent)
        with tempfile.TemporaryDirectory() as tmp:
            index = Path(tmp) / "index"
            self.git("read-tree", parent, index=index)
            for path, content in sorted(files.items()):
                blob = self.git("hash-object", "-w", "--stdin", data=content.encode("utf-8"))
                self.git("update-index", "--add", "--cacheinfo",
                         "100644," + checked_sha(blob) + "," + path, index=index)
            tree = checked_sha(self.git("write-tree", index=index))
            return checked_sha(self.git("commit-tree", tree, "-p", parent,
                                        "-m", "Prepare reviewed catalog contribution"))

    def compare_and_swap(self, *, repository, branch, expected, commit):
        checked_sha(expected)
        checked_sha(commit)
        if self.git("rev-parse", commit + "^") != expected:
            raise ValueError("Candidate parent mismatch")
        remote = self.remote_for(repository)
        ref = "refs/heads/" + branch
        self.git("check-ref-format", ref)
        # Explicit lease plus direct-parent check permits only the intended
        # fast-forward; a concurrent ref change fails the lease.
        self.git("push", "--no-verify", "--force-with-lease=" + ref + ":" + expected,
                 "--", remote, commit + ":" + ref)

    def create_branch(self, *, branch, commit):
        checked_sha(commit)
        ref = "refs/heads/" + branch
        self.git("check-ref-format", ref)
        self.git("push", "--no-verify", "--force-with-lease=" + ref + ":",
                 "--", self.maintainer_remote, commit + ":" + ref)
