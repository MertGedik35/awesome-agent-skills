"""Offline, synthetic benchmark for evidence lookup and revision collection.

No networking, installation, model calls, or changes to evidence registries.
Synthetic Git IDs and records are test fixtures, never verification evidence.
"""
import argparse
import hashlib
import json
import platform
import statistics
import time
import tracemalloc

if __package__:
    from .check_revision_drift import audit
    from .collect_revisions import collect
    from .evidence_index import build, render_files
    from .revision_source import resolve_revision
else:
    from check_revision_drift import audit
    from collect_revisions import collect
    from evidence_index import build, render_files
    from revision_source import resolve_revision


def wire(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def digest(value):
    return hashlib.sha1(value.encode("utf-8")).hexdigest()


def fixture(size, per_repo=50):
    """One reviewed-style revision and one synthetic evaluation per skill."""
    skills, revisions, evaluations, responses = [], [], [], {}
    for i in range(size):
        repo = f"benchmark/repo-{i // per_repo:04d}"
        name = f"skill-{i:06d}"
        sid = repo + "@" + name
        base = "/repos/" + repo + "/git/"
        commit, root = digest(repo + ":commit"), digest(repo + ":root")
        directory, blob = digest(sid + ":tree"), digest(sid + ":manifest")
        responses[base + "commits/" + commit] = {
            "sha": commit, "tree": {"sha": root}}
        root_obj = responses.setdefault(base + "trees/" + root, {"sha": root, "tree": []})
        root_obj["tree"].append({"path": name, "type": "tree", "mode": "040000", "sha": directory})
        responses[base + "trees/" + directory] = {"sha": directory, "tree": [
            {"path": "SKILL.md", "type": "blob", "mode": "100644", "sha": blob}]}
        skills.append({"id": sid, "name": name, "description": "Synthetic benchmark skill",
                       "category": "benchmark", "source": {"repository": repo, "skill_path": name, "ref": "main",
                       "verified_commit_sha": commit, "verified_blob_sha": blob}})
        revisions.append({"skill_id": sid, "commit": commit, "directory_tree": directory,
                          "manifest_blob": blob, "declared_version": None, "observed_on": "2026-01-01"})
        evaluations.append({"skill_id": sid, "commit": commit, "directory_tree": directory,
                            "kind": "static", "environment": {"host": "synthetic", "host_version": None,
                            "model": None, "model_version": None, "os": None, "tools": []},
                            "method": "Synthetic benchmark fixture only", "outcome": "unknown",
                            "observed_on": "2026-01-01", "reporter": "synthetic",
                            "affiliation": "maintainer", "application_mode": "not_applicable",
                            "run_id": "synthetic-" + name,
                            "limitations": ["Not an observed evaluation; benchmark fixture only"]})
    return {"skills": skills}, {"schema_version": "1.0.0", "records": revisions}, {
        "schema_version": "1.0.0", "records": evaluations}, responses


def measure(operation, repeats):
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        operation()
        samples.append((time.perf_counter() - start) * 1000)
    tracemalloc.start()
    try:
        operation()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {"median_ms": round(statistics.median(samples), 3), "peak_python_bytes": peak}


def bucket_key(sid):
    return hashlib.sha256(sid.encode("utf-8")).hexdigest()[:2]


def full_lookup(ids, revisions_wire, evaluations_wire):
    found = {sid: {"revisions": [], "evaluations": []} for sid in ids}
    for name, payload in (("revisions", revisions_wire), ("evaluations", evaluations_wire)):
        for record in json.loads(payload)["records"]:
            if record["skill_id"] in found:
                found[record["skill_id"]][name].append(record)
    return found


def selective_lookup(ids, bucket_wires):
    decoded = {key: json.loads(bucket_wires[key])["skills"]
               for key in {bucket_key(sid) for sid in ids}}
    return {sid: decoded[bucket_key(sid)][sid] for sid in ids}


def routed_lookup(ids, files):
    routes = json.loads(files["routes.json"])["skills"]
    decoded = {name: json.loads(files[name])["skills"]
               for name in {routes[sid] for sid in ids}}
    return {sid: decoded[routes[sid]][sid] for sid in ids}


def collector_counts(catalog, responses, use_cache, reviewed_records=()):
    calls = total_bytes = 0

    def request(path):
        nonlocal calls, total_bytes
        calls += 1
        total_bytes += len(wire(responses[path]))
        return responses[path]

    if use_cache:
        report = {}
        records, failures = collect(catalog["skills"], request, "2026-01-01",
                                    reviewed_records=reviewed_records, report=report)
        if failures or not report["complete"] or len(records["records"]) + report["reused"] != len(catalog["skills"]):
            raise RuntimeError("Synthetic collection incomplete")
    else:
        for skill in catalog["skills"]:
            resolve_revision(skill["source"], request)
    result = {"mock_requests": calls, "mock_response_bytes": total_bytes}
    if use_cache:
        result.update(reused=report["reused"], collected=report["collected"])
    return result


def drift_counts(catalog, responses, reviewed_records, changed_repos):
    """Mock ref changes are commit-only; unchanged refs reuse exact old subtree identity."""
    objects = dict(responses)
    repos = {}
    for skill in catalog["skills"]:
        source = skill["source"]
        repos[source["repository"]] = source["verified_commit_sha"]
    for i, (repo, old) in enumerate(sorted(repos.items())):
        base = "/repos/" + repo
        commit = digest(repo + ":moving") if i < changed_repos else old
        objects[base + "/commits/main"] = {"sha": commit}
        if commit != old:
            objects[base + "/git/commits/" + commit] = {
                "sha": commit, "tree": responses[base + "/git/commits/" + old]["tree"]}
    calls, total_bytes = 0, 0
    def request(path):
        nonlocal calls, total_bytes
        calls += 1
        total_bytes += len(wire(objects[path]))
        return objects[path]
    _, report = audit(catalog["skills"], reviewed_records, request)
    if not report["complete"] or report["requests"] != calls:
        raise RuntimeError("Synthetic moving-ref audit incomplete")
    return {"mock_requests": calls, "mock_response_bytes": total_bytes,
            "counts": report["counts"], "cache_hits": report["cache_hits"]}


def benchmark(size, shortlist, repeats):
    catalog, revisions, evaluations, responses = fixture(size)
    # Synthetic trusted bindings only; deliberately never import them into real registries.
    reviewed = [{**record, "source": {"repository": skill["source"]["repository"],
                                     "skill_path": skill["source"]["skill_path"]}}
                for skill, record in zip(catalog["skills"], revisions["records"])]
    ninety = reviewed[:size * 9 // 10]
    ids = [catalog["skills"][i * size // shortlist]["id"] for i in range(shortlist)]
    revision_wire, evaluation_wire = wire(revisions), wire(evaluations)
    index = build(catalog, revisions, evaluations)
    bucket_wires = {key: wire(bucket) for key, bucket in index.items()}
    keys = {bucket_key(sid) for sid in ids}
    full = full_lookup(ids, revision_wire, evaluation_wire)
    selective = selective_lookup(ids, bucket_wires)
    published_files = render_files(catalog, revisions, evaluations)
    routes = json.loads(published_files["routes.json"])["skills"]
    filenames = {routes[sid] for sid in ids}
    if full != selective or full != routed_lookup(ids, published_files):
        raise RuntimeError("Selective lookup does not preserve evidence")
    return {
        "skills": size, "shortlist": shortlist, "source_repositories": (size + 49) // 50,
        "index_build": {**measure(lambda: {k: wire(v) for k, v in
                                           build(catalog, revisions, evaluations).items()}, repeats),
                        "buckets": len(index),
                        "all_bucket_bytes": sum(map(len, bucket_wires.values())),
                        "largest_bucket_bytes": max(map(len, bucket_wires.values()))},
        "full_evidence_lookup": {**measure(lambda: full_lookup(ids, revision_wire, evaluation_wire), repeats),
                                 "file_requests": 2,
                                 "uncompressed_json_bytes": len(revision_wire) + len(evaluation_wire)},
        "selective_evidence_lookup": {**measure(lambda: selective_lookup(ids, bucket_wires), repeats),
                                      "file_requests": len(keys),
                                      "uncompressed_json_bytes": sum(len(bucket_wires[k]) for k in keys)},
        "route_map_evidence_lookup": {
            **measure(lambda: routed_lookup(ids, published_files), repeats),
            "file_requests": 1 + len(filenames),
            "routing_map_bytes": len(published_files["routes.json"]),
            "uncompressed_json_bytes": len(published_files["routes.json"]) +
                                       sum(len(published_files[name]) for name in filenames)},
        "moving_ref_audit": {
            "all_refs_unchanged": drift_counts(catalog, responses, reviewed, 0),
            "10_percent_repos_changed": drift_counts(catalog, responses, reviewed, ((size + 49) // 50) // 10),
            **measure(lambda: drift_counts(catalog, responses, reviewed, ((size + 49) // 50) // 10), repeats)},
        "revision_collection": {
            "uncached": collector_counts(catalog, responses, False),
            "cached": collector_counts(catalog, responses, True),
            "90_percent_reused": collector_counts(catalog, responses, True, ninety),
            "all_reused": collector_counts(catalog, responses, True, reviewed),
            **measure(lambda: collector_counts(catalog, responses, True), repeats)},
    }


def positive(value):
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=positive, default=[1000, 10000])
    parser.add_argument("--shortlist", type=positive, default=5)
    parser.add_argument("--repeats", type=positive, default=3)
    args = parser.parse_args()
    if any(size < args.shortlist for size in args.sizes):
        parser.error("shortlist cannot exceed any scenario size")
    print(json.dumps({"fixture": "synthetic; not verification evidence",
                      "python": platform.python_version(), "platform": platform.platform(),
                      "repeats": args.repeats,
                      "scenarios": [benchmark(size, args.shortlist, args.repeats) for size in args.sizes]},
                     indent=2))


if __name__ == "__main__":
    main()
