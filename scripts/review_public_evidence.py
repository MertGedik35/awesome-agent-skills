"""Offline review signals for public evidence; never print matched content."""
import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "1.1.0"
MAX_BYTES = 1_048_576
MAX_TOTAL_BYTES = 8_388_608
MAX_FILES = 512
MAX_FINDINGS = 256
MAX_JSON_DEPTH = 64
MAX_JSON_NODES = 100_000
MAX_DECODE_ROUNDS = 4
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
JSON_ESCAPE_MARKERS = ("\\u", "\\\\", "\\/", '\\"', "\\n", "\\t", "\\r", "\\b", "\\f")

PATTERNS = {
    "private-key": re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"),
    "aws-access-key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "local-user-path": re.compile(
        r"(?i)(?<![A-Za-z0-9+.-])(?:[A-Z]:[\\/]+Users[\\/]+|/(?:home|Users)/+)[^\s/\\]+"
    ),
    "credential-url": re.compile(r"https?://[^\s/@:]+:[^\s/@]+@"),
    "credential-query": re.compile(
        r"(?i)[?&](?:access_token|api[_-]?key|token|signature|sig)=[a-z0-9_~.%+/-]{12,}"
    ),
    "private-host-url": re.compile(
        r"(?i)https?://(?:[a-z0-9-]+\.)+(?:internal|corp|local)(?![a-z0-9.-])"
    ),
}

LIMITS = {
    "max_bytes": MAX_BYTES,
    "max_total_bytes": MAX_TOTAL_BYTES,
    "max_files": MAX_FILES,
    "max_findings": MAX_FINDINGS,
    "max_json_depth": MAX_JSON_DEPTH,
    "max_json_nodes": MAX_JSON_NODES,
}


class ScanBudget:
    def __init__(self):
        self.files = 0
        self.bytes = 0

    def reserve_file(self):
        self.files += 1
        if self.files > MAX_FILES:
            raise ReviewRejected("file-limit")

    def add_bytes(self, size):
        self.bytes += size
        if self.bytes > MAX_TOTAL_BYTES:
            raise ReviewRejected("byte-limit")


class ReviewRejected(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def is_link(path):
    """Return True for symlinks, junctions and other reparse points."""
    try:
        info = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    return bool(getattr(info, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT)


def decode_json_escapes(text):
    """Decode JSON string escapes in untrusted text without evaluating content."""
    decoded = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char != "\\" or index + 1 >= length:
            decoded.append(char)
            index += 1
            continue
        marker = text[index + 1]
        simple = {
            '"': '"',
            "\\": "\\",
            "/": "/",
            "b": "\b",
            "f": "\f",
            "n": "\n",
            "r": "\r",
            "t": "\t",
        }
        if marker in simple:
            decoded.append(simple[marker])
            index += 2
            continue
        hex_digits = text[index + 2:index + 6]
        if marker == "u" and len(hex_digits) == 4 and all(
            digit in "0123456789abcdefABCDEF" for digit in hex_digits
        ):
            decoded.append(chr(int(hex_digits, 16)))
            index += 6
            continue
        decoded.append(char)
        index += 1
    return "".join(decoded)


def fully_decode_json_escapes(text):
    current = text
    for _ in range(MAX_DECODE_ROUNDS):
        updated = decode_json_escapes(current)
        if updated == current:
            return current
        current = updated
    return current


def matching_rules(text):
    return [name for name, pattern in PATTERNS.items() if pattern.search(text)]


def finding(rule, channel, line=None, pointer=None):
    return {"rule": rule, "channel": channel, "line": line, "pointer": pointer}


def scan_lines(text, channel):
    findings = []
    for number, line in enumerate(text.splitlines(), 1):
        for rule in matching_rules(line):
            findings.append(finding(rule, channel, number))
        if channel == "raw" and any(marker in line for marker in JSON_ESCAPE_MARKERS):
            decoded = fully_decode_json_escapes(line)
            if decoded != line:
                for rule in matching_rules(decoded):
                    findings.append(finding(rule, "escaped", number))
    return findings


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReviewRejected("duplicate-json-key")
        result[key] = value
    return result


def reject_json_constant(value):
    raise ReviewRejected("malformed-json")


def load_json_document(text):
    try:
        return json.loads(
            text,
            object_pairs_hook=unique_json_object,
            parse_constant=reject_json_constant,
        )
    except ReviewRejected:
        raise
    except (json.JSONDecodeError, RecursionError, ValueError, TypeError):
        raise ReviewRejected("malformed-json") from None


def walk_json_strings(value, pointer="$", depth=0, counter=None):
    if counter is None:
        counter = {"nodes": 0}
    if depth > MAX_JSON_DEPTH:
        raise ReviewRejected("json-limit")
    counter["nodes"] += 1
    if counter["nodes"] > MAX_JSON_NODES:
        raise ReviewRejected("json-limit")
    if isinstance(value, str):
        yield pointer, value
        return
    if isinstance(value, dict):
        for index, key in enumerate(sorted(value)):
            child_pointer = pointer + "/" + str(index)
            if isinstance(key, str):
                yield child_pointer + "/<key>", key
            yield from walk_json_strings(value[key], child_pointer, depth + 1, counter)
        return
    if isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk_json_strings(child, pointer + "/" + str(index), depth + 1, counter)
        return
    if value is None or isinstance(value, (bool, int, float)):
        return
    raise ReviewRejected("malformed-json")


def scan_decoded_json(document):
    findings = []
    for pointer, text in walk_json_strings(document):
        decoded = fully_decode_json_escapes(text)
        for candidate in (text, decoded) if decoded != text else (text,):
            for rule in matching_rules(candidate):
                findings.append(finding(rule, "decoded", pointer=pointer))
    return findings


def looks_like_json(text, path=None):
    if path is not None and path.suffix.lower() == ".json":
        return True
    stripped = text.lstrip()
    return stripped.startswith("{") or stripped.startswith("[")


def normalize_findings(findings):
    unique = []
    seen = set()
    for item in findings:
        key = (item["rule"], item["channel"], item["line"], item["pointer"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    unique.sort(key=lambda item: (
        item["channel"],
        item["line"] is None,
        item["line"] or 0,
        item["pointer"] or "",
        item["rule"],
    ))
    if len(unique) > MAX_FINDINGS:
        raise ReviewRejected("finding-limit")
    return unique


def review_text(text, path=None, require_json=False):
    """Return redacted findings for untrusted text."""
    findings = scan_lines(text, "raw")
    parse_json = require_json or looks_like_json(text, path)
    if parse_json:
        document = load_json_document(text)
        findings.extend(scan_decoded_json(document))
    return normalize_findings(findings)


def review_signals(text):
    """Return stable rule IDs and line numbers, not secret values."""
    try:
        findings = review_text(text)
    except ReviewRejected:
        findings = scan_lines(text, "raw")
        findings = normalize_findings(findings)
    pairs = []
    seen = set()
    for item in findings:
        line = item["line"] if item["line"] is not None else 1
        pair = (item["rule"], line)
        if pair not in seen:
            seen.add(pair)
            pairs.append(pair)
    pairs.sort(key=lambda item: (item[1], item[0]))
    return pairs


def absolute_lexical(path):
    return Path(os.path.abspath(path))


def real_norm(path):
    return os.path.normcase(os.path.realpath(os.fspath(path)))


def within_root(path, root):
    child = real_norm(path)
    parent = real_norm(root)
    if child == parent:
        return True
    prefixes = [parent + os.sep]
    if os.altsep:
        prefixes.append(parent + os.altsep)
    return any(child.startswith(prefix) for prefix in prefixes)


def chain_has_link(path, root):
    current = absolute_lexical(path)
    root_path = absolute_lexical(root)
    if not within_root(current, root_path):
        return False
    root_real = real_norm(root_path)
    for _ in range(256):
        if is_link(current):
            return True
        if real_norm(current) == root_real:
            return False
        parent = current.parent
        if parent == current:
            return True
        current = parent
    return True


def resolve_under_root(path, root):
    if "\x00" in os.fspath(path) or "\x00" in os.fspath(root):
        raise ReviewRejected("unsafe-path")
    if chain_has_link(path, root) or not within_root(path, root):
        if is_link(path) or chain_has_link(path, root):
            raise ReviewRejected("symlink")
        raise ReviewRejected("path-escape")
    candidate = absolute_lexical(path if Path(path).is_absolute() else Path.cwd() / path)
    try:
        resolved = candidate.resolve(strict=True)
        root_resolved = Path(root).resolve(strict=True)
    except FileNotFoundError:
        raise ReviewRejected("unreadable") from None
    except OSError:
        raise ReviewRejected("unreadable") from None
    if not within_root(resolved, root_resolved):
        raise ReviewRejected("path-escape")
    if is_link(candidate) or is_link(resolved):
        raise ReviewRejected("symlink")
    return resolved


def walk_failed(error):
    raise ReviewRejected("unreadable") from error


def open_regular_file(path, budget):
    flags = os.O_RDONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(path, flags)
    except OSError:
        raise ReviewRejected("unreadable") from None
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise ReviewRejected("not-regular-file")
        if info.st_size > MAX_BYTES:
            raise ReviewRejected("too-large")
        budget.add_bytes(info.st_size)
        chunks = []
        remaining = MAX_BYTES + 1
        while remaining > 0:
            chunk = os.read(descriptor, remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        data = b"".join(chunks)
    finally:
        os.close(descriptor)
    if len(data) > MAX_BYTES:
        raise ReviewRejected("too-large")
    if b"\x00" in data:
        raise ReviewRejected("unsupported-encoding")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ReviewRejected("unsupported-encoding") from None


def collect_targets(path, root, budget):
    resolved = resolve_under_root(path, root)
    if resolved.is_file():
        return [resolved]
    if not resolved.is_dir():
        raise ReviewRejected("not-regular-file")
    targets = []
    try:
        walker = os.walk(resolved, followlinks=False, onerror=walk_failed)
        for dirpath, dirnames, filenames in walker:
            current = Path(dirpath)
            if is_link(current):
                raise ReviewRejected("symlink")
            dirnames.sort()
            filenames.sort()
            for name in list(dirnames):
                child = current / name
                if is_link(child):
                    raise ReviewRejected("symlink")
            for name in filenames:
                child = current / name
                if is_link(child):
                    raise ReviewRejected("symlink")
                if not child.is_file():
                    raise ReviewRejected("not-regular-file")
                if not within_root(child, root):
                    raise ReviewRejected("path-escape")
                if budget.files + len(targets) + 1 > MAX_FILES:
                    raise ReviewRejected("file-limit")
                targets.append(child)
    except ReviewRejected:
        raise
    except OSError:
        raise ReviewRejected("unreadable") from None
    if not targets:
        raise ReviewRejected("empty-scan")
    return targets


def review_file(path, root, budget):
    resolved = resolve_under_root(path, root)
    if not resolved.is_file():
        raise ReviewRejected("not-regular-file")
    text = open_regular_file(resolved, budget)
    require_json = resolved.suffix.lower() == ".json"
    findings = review_text(text, resolved, require_json=require_json)
    status = "findings" if findings else "clean"
    return {
        "status": status,
        "reason": None,
        "findings": findings,
    }


def rejected_input(reason):
    return {
        "status": "rejected",
        "reason": reason,
        "findings": [],
    }


def review_paths(paths, root=ROOT):
    if not paths:
        return [rejected_input("empty-scan")]
    results = []
    budget = ScanBudget()
    root = Path(root)
    try:
        root = root.resolve(strict=True)
    except OSError:
        return [rejected_input("unreadable") for _ in paths]
    for path in paths:
        path = Path(path)
        try:
            targets = collect_targets(path, root, budget)
        except ReviewRejected as exc:
            results.append(rejected_input(exc.reason))
            if exc.reason in ("file-limit", "byte-limit"):
                return number_inputs(results or [rejected_input(exc.reason)])
            continue
        for resolved in targets:
            try:
                budget.reserve_file()
                results.append(review_file(resolved, root, budget))
            except ReviewRejected as exc:
                results.append(rejected_input(exc.reason))
                if exc.reason in ("file-limit", "byte-limit"):
                    return number_inputs(results)
    if not results:
        return [rejected_input("empty-scan")]
    return number_inputs(results)


def number_inputs(results):
    numbered = []
    for index, item in enumerate(results, 1):
        numbered.append({
            "index": index,
            "status": item["status"],
            "reason": item["reason"],
            "findings": item["findings"],
        })
    return numbered


def build_report(paths, root=ROOT):
    inputs = review_paths(paths, root)
    ok = bool(inputs) and all(item["status"] == "clean" for item in inputs)
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": "review_public_evidence",
        "ok": ok,
        "limits": dict(LIMITS),
        "inputs": inputs,
    }


def render_json(report):
    return json.dumps(report, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n"


def render_text(report):
    lines = []
    for item in report["inputs"]:
        label = "Evidence input " + str(item["index"])
        if item["status"] == "rejected":
            lines.append(label + ": rejected " + item["reason"])
            continue
        for entry in item["findings"]:
            location = "line " + str(entry["line"]) if entry["line"] is not None else "decoded"
            if entry["pointer"]:
                location += " " + entry["pointer"]
            lines.append(label + ", " + location + ": " + entry["rule"])
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def write_exclusive(path, text):
    with Path(path).open("x", encoding="utf-8", newline="\n") as target:
        target.write(text)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--output", type=Path, help="Write a new UTF-8 report instead of stdout")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    report = build_report(args.paths, args.root)
    rendered = render_json(report) if args.format == "json" else render_text(report)
    if args.output:
        try:
            if is_link(args.output):
                raise OSError("symlink output")
            write_exclusive(args.output, rendered)
        except OSError:
            return 1
    elif rendered:
        sys.stdout.buffer.write(rendered.encode("utf-8"))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
