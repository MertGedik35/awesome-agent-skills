"""Offline synthetic scale benchmark using the production evidence renderer."""
import json
import time
import tracemalloc
from evidence_index import ROOT, read_json, render_files, encode


def benchmark(n, coverage):
    revision = read_json(ROOT / "evidence/revisions.json")["records"][0]
    requirement = read_json(ROOT / "evidence/requirements.json")["records"][0]
    ids = [f"benchmark/repo@skill-{i}" for i in range(n)]
    catalog = {"skills": [{"id": sid} for sid in ids]}
    revisions = {"records": [dict(revision, skill_id=sid) for sid in ids]}
    requirements = {"records": [dict(requirement, skill_id=sid)
                                for sid in ids[:int(n * coverage)]]}
    evaluations = {"records": []}
    tracemalloc.start()
    start = time.perf_counter()
    files = render_files(catalog, revisions, evaluations, requirements)
    render_ms = (time.perf_counter() - start) * 1000
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    start = time.perf_counter()
    routes = json.loads(files["routes.json"])
    names = {routes["skills"][sid] for sid in ids[:5]}
    buckets = {name: json.loads(files[name]) for name in names}
    for sid in ids[:5]:
        assert sid in buckets[routes["skills"][sid]]["skills"]
    lookup_ms = (time.perf_counter() - start) * 1000
    full = sum(len(encode(doc)) for doc in (revisions, evaluations, requirements))
    warm = sum(len(files[name]) for name in names)
    cold = warm + len(files["routes.json"])
    return dict(skills=n, coverage=coverage, full_bytes=full,
                cold_bytes=cold, warm_bytes=warm, cold_reads=1+len(names),
                render_ms=render_ms, lookup_ms=lookup_ms, render_peak_bytes=peak)


if __name__ == "__main__":
    print(json.dumps([benchmark(n, coverage) for n in (1000, 10000)
                      for coverage in (0.1, 1.0)], indent=2))
