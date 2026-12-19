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
