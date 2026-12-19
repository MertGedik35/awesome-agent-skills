"""Classify observed Git revisions without advancing reviewed snapshots."""


def classify(previous, current):
    """Compare (commit, manifest blob, directory tree) for one skill path."""
    if current is None:
        return 'unavailable'
    old_commit, old_blob, old_tree = previous
    commit, blob, tree = current
    if commit == old_commit and (blob, tree) != (old_blob, old_tree):
        raise ValueError('Inconsistent objects for identical commit and path')
    if tree == old_tree and blob != old_blob:
        raise ValueError('Inconsistent manifest for identical tree')
    if blob != old_blob:
        return 'manifest_changed'
    if tree != old_tree:
        return 'directory_changed'
    return 'unchanged' if commit == old_commit else 'commit_only'
