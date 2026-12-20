"""Compare validated functional observations; never infer causal effects."""
import re


def compare_runs(a, b):
    incompatible = ("incomparable", "inconclusive")
    if a.get("skill_id") != b.get("skill_id") or not a.get("skill_id"):
        return incompatible
    if any(r.get("kind") != "functional" for r in (a,b)):
        return incompatible
    if not a.get("run_id") or not b.get("run_id") or a["run_id"] == b["run_id"]:
        return incompatible
    if a.get("application_mode") not in ("manual","native") or a.get("application_mode") != b.get("application_mode"):
        return incompatible
    method = a.get("method")
    if not isinstance(method, str) or not method.strip() or method != b.get("method"):
        return incompatible
    for key in ("task_fixture","rubric"):
        x, y = (r.get(key, {}).get("sha256") for r in (a,b))
        if not isinstance(x,str) or not re.fullmatch("[a-f0-9]{64}",x) or x != y:
            return incompatible
    envs = [r.get("environment",{}) for r in (a,b)]
    for env in envs:
        if any(not isinstance(env.get(k),str) or not env[k].strip()
               for k in ("host","host_version","model","model_version","os")):
            return incompatible
        if not isinstance(env.get("tools"),list):
            return incompatible
    optional = ("os_version", "architecture", "runtime", "runtime_version", "permission_profile")
    for key in optional:
        known = [isinstance(env.get(key), str) and bool(env[key].strip()) for env in envs]
        if known[0] != known[1]:
            return incompatible
    normalized = [{k:v for k,v in env.items() if k not in optional or v}
                  for env in envs]
    env_changed = dict(normalized[0],tools=sorted(envs[0]["tools"])) != dict(normalized[1],tools=sorted(envs[1]["tools"]))
    if any(not isinstance(r.get("directory_tree"),str) or not re.fullmatch("[a-f0-9]{40}",r["directory_tree"]) for r in (a,b)):
        return incompatible
    revision_changed = a["directory_tree"] != b["directory_tree"]
    if revision_changed and env_changed:
        return incompatible
    axis = "revision" if revision_changed else "environment" if env_changed else "repeat"
    outcomes = (a.get("outcome"),b.get("outcome"))
    if any(o not in ("pass","fail") for o in outcomes):
        return axis,"inconclusive"
    if axis == "repeat":
        return axis,"unchanged" if outcomes[0] == outcomes[1] else "variable"
    return axis, {("pass","fail"):"regression",("fail","pass"):"improvement",
                  ("pass","pass"):"unchanged",("fail","fail"):"unchanged"}[outcomes]
