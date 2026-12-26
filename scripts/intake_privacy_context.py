"""Public-safe privacy finding context. Never suppresses findings or authorizes acceptance."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from .review_public_evidence import PATTERNS, review_text

CREDENTIAL_URL = re.compile(
    r"https?://[^\s/@:]+:[^\s/@]+@[A-Za-z0-9.\-:_\[\]]+",
    re.I,
)
RESERVED_SUFFIXES = (".invalid", ".example", ".test", ".localhost")
RESERVED_HOSTS = {
    "example.com", "example.net", "example.org", "localhost",
}
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _host_labels(host):
    labels = []
    if not host:
        return ["unparsed-host"]
    hostname = host.strip("[]").lower()
    if hostname in LOOPBACK_HOSTS or hostname.startswith("127."):
        labels.append("loopback-host")
    if hostname in RESERVED_HOSTS or hostname.endswith(RESERVED_SUFFIXES):
        labels.append("reserved-documentation-host")
    if "loopback-host" not in labels and "reserved-documentation-host" not in labels:
        labels.append("non-reserved-host")
    return labels


def credential_url_context(line):
    """Return host-class labels for credential-shaped URLs; never return the URL."""
    if not isinstance(line, str):
        raise ValueError("Privacy context requires text")
    labels = set()
    matches = list(CREDENTIAL_URL.finditer(line))
    if not matches:
        return ["unparsed-credential-url"]
    for match in matches:
        raw = match.group(0)
        try:
            parsed = urlsplit(raw)
        except ValueError:
            labels.add("unparsed-host")
            continue
        labels.update(_host_labels(parsed.hostname or ""))
        userinfo = ""
        if parsed.username:
            userinfo += parsed.username
        if parsed.password:
            userinfo += ":" + parsed.password
        if userinfo or "@" in raw:
            labels.add("userinfo-present")
        lowered = userinfo.lower()
        if "127." in lowered or "localhost" in lowered or "[::1]" in lowered:
            labels.add("userinfo-loopback-literal")
    return sorted(labels)


def privacy_finding_context(text):
    """Describe privacy findings without matched values or path exemptions."""
    findings = review_text(text)
    contexts = []
    lines = text.splitlines()
    for finding in findings:
        item = {
            "rule": finding["rule"],
            "channel": finding["channel"],
            "line": finding["line"],
            "pointer": finding["pointer"],
            "context_labels": ["finding-retained"],
            "publication_authorized": False,
            "acceptance_effect": "none",
        }
        line_no = finding.get("line")
        if finding["rule"] == "credential-url" and type(line_no) is int and 1 <= line_no <= len(lines):
            item["context_labels"] = ["finding-retained", *credential_url_context(lines[line_no - 1])]
        contexts.append(item)
    return {
        "schema_version": "1.0.0",
        "finding_count": len(findings),
        "findings": contexts,
        "privacy_rules": sorted(PATTERNS),
        "publication_authorized": False,
        "merge_authorized": False,
        "acceptance_effect": "none",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    text = args.path.read_text(encoding="utf-8")
    print(json.dumps(privacy_finding_context(text), sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
