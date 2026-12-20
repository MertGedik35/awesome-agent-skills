"""Offline review signals for public evidence; never print matched content."""
import re

PATTERNS = {
    "private-key": re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"),
    "aws-access-key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "local-user-path": re.compile(r"(?i)(?:[A-Z]:[\\\\/]Users[\\\\/]|/(?:home|Users)/)[^\s/\\\\]+"),
    "credential-url": re.compile(r"https?://[^\s/@:]+:[^\s/@]+@"),
}


def review_signals(text):
    """Return stable rule IDs and line numbers, not secret values."""
    return [(name, number)
            for number, line in enumerate(text.splitlines(), 1)
            for name, pattern in PATTERNS.items() if pattern.search(line)]


def main():
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    failed = False
    for index, path in enumerate(args.paths, 1):
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError("not a regular evidence file")
            findings = review_signals(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            print(f"Evidence input {index}: unreadable or unsupported")
            failed = True
            continue
        for rule, line in findings:
            print(f"Evidence input {index}, line {line}: {rule}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
