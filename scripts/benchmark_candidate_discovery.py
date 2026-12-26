"""Synthetic incremental manifest selection benchmark, no network or evidence writes."""
import json
import statistics
import time
from .discover_candidates import known_paths, select_paths


def scenario(size, repeats=5):
    repo = "example/benchmark"
    entries = [{"path": f"skills/skill-{i:06d}/SKILL.md"} for i in range(size)]
    catalog = {"skills": [{"source": {"repository": repo,
                    "skill_path": f"skills/skill-{i:06d}"}} for i in range(size * 9 // 10)]}
    timings = []
    for _ in range(repeats):
        start = time.perf_counter()
        new, skipped = select_paths(repo, entries, known_paths(catalog))
        timings.append((time.perf_counter() - start)*1000)
        if skipped != size * 9 // 10 or len(new) + skipped != size:
            raise ValueError("Incorrect incremental selection")
    return {"manifest_paths": size, "existing_paths_skipped": skipped,
            "new_paths_selected": len(new), "median_ms": round(statistics.median(timings), 3),
            "network_requests": 0, "synthetic": True}


if __name__ == "__main__":
    print(json.dumps({"scenarios": [scenario(1000), scenario(10000)]}, indent=2))
