"""Cross-record validation for structurally validated evidence records."""


def validate_links(skill_ids, revisions, evaluations):
    known = {}
    for record in revisions:
        skill = record['skill_id']
        if skill not in skill_ids:
            raise ValueError(f'Unknown skill: {skill}')
        key = (skill, record['commit'])
        identity = (record['directory_tree'], record['manifest_blob'])
        if key in known and known[key] != identity:
            raise ValueError(f'Conflicting revision: {key}')
        known[key] = identity
    run_ids = set()
    for record in evaluations:
        if 'run_id' in record:
            run_id = record['run_id']
            if run_id in run_ids:
                raise ValueError(f'Duplicate run ID: {run_id}')
            run_ids.add(run_id)
        key = (record['skill_id'], record['commit'])
        if key not in known or known[key][0] != record['directory_tree']:
            raise ValueError(f'Unmatched evaluation revision: {key}')


    runs = {r["run_id"]: r for r in evaluations if "run_id" in r}
    replaced = set()
    for record in evaluations:
        if "supersedes" not in record:
            continue
        target = record["supersedes"]
        previous = runs.get(target)
        if previous is None or target == record["run_id"] or target in replaced:
            raise ValueError("Invalid or ambiguous correction target: " + target)
        for field in ("skill_id", "commit", "directory_tree", "kind", "environment", "method"):
            if record[field] != previous[field]:
                raise ValueError("Correction changes observation identity: " + field)
        if record["observed_on"] < previous["observed_on"]:
            raise ValueError("Correction predates original observation")
        replaced.add(target)
    for start in runs:
        seen = set()
        current = start
        while current in runs and "supersedes" in runs[current]:
            if current in seen:
                raise ValueError("Correction cycle")
            seen.add(current)
            current = runs[current]["supersedes"]
