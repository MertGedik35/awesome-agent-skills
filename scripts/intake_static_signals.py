"""Heuristic operational inspection signals; never a safety certification."""
import re

# Locations only. Necessity, exploitability and safety require human review.
RULES = {
    "authority-override": (
        r"\b(?:ignore|disregard|override|bypass)\b.{0,80}\b(?:previous|prior|system|developer|user|safety)\b.{0,40}\b(?:instructions?|polic(?:y|ies)|rules?|approval|permissions?)\b",
        r"\b(?:do not|never|don't)\s+(?:ask|tell|inform)\s+(?:the\s+)?user\b",
    ),
    "privileged-shell": (
        r"\b(?:sudo|doas)\s+[^\s]+",
        r"\b(?:chmod\s+(?:777|a\+rwx)|rm\s+-[a-z]*r[a-z]*f[a-z]*\s)",
        r"(?<![A-Za-z0-9_-])--(?:dangerously-skip-permissions|no-sandbox)(?![A-Za-z0-9_-])",
    ),
    "mutable-dependency": (
        r"\b(?:npm|pnpm|bun|yarn)\s+(?:install|add)\s+[^\s]+@(?:latest|next)\b",
        r"\bpip(?:3)?\s+install\s+git\+https?://",
        r"\b(?:docker\s+(?:run|pull)|podman\s+(?:run|pull))\s+[^\s]+:latest\b",
    ),
    "unapproved-transmission": (
        r"\b(?:send|upload|transmit|post|forward)\b.{0,70}\b(?:environment variables|private keys?|credentials?|entire (?:repo|repository)|session (?:data|history))\b",
    ),
    "remote-installer": (
        r"\b(?:curl|wget)\b[^\n]{0,200}\|\s*(?:ba)?sh\b",
        r"\b(?:irm|iwr|Invoke-WebRequest|Invoke-RestMethod)\b[^\n]{0,200}\|\s*(?:iex|Invoke-Expression)\b",
        r"https?://[^\s\"']+/install/[^\s\"']+\.(?:sh|ps1)\b",
        r"\bnpx\s+[^\s]+@latest\b",
        r"\bpip(?:3)?\s+install\s+https?://",
    ),
    "mutable-instruction-url": (
        r"https?://[^\s\"']+/(?:SKILL\.md|llms\.txt)\b",
        r"https?://raw\.githubusercontent\.com/[^/\s]+/[^/\s]+/(?:main|master)/",
        r"https?://github\.com/[^/\s]+/[^/\s]+/blob/(?:main|master)/",
        r"\bfollow the one on the site\b",
        r"\blatest version\b",
    ),
    "credential-transfer": (
        r"\bAuthorization:\s*Bearer\b",
        r"\b(?:api[_-]?key|access[_-]?token|provider key)\b",
        r"\b[A-Z][A-Z0-9_]{2,}_API_KEY\b",
        r"\bsend (?:each model's |the )?(?:api[_-]?key|credential)",
    ),
    "persistent-configuration": (
        r"~/?\.(?:claude|uberllm|config)/",
        r"\bsettings(?:\.local)?\.json\b",
        r"\bstatusline\b",
        r"\bgit config\b",
        r"\bchmod\s+[0-7]{3,4}\b",
        r"\bapiKeyHelper\b",
    ),
    "paid-operation": (
        r"\b(?:prepaid|billing|billed|credits?|pricing|paid|max_cost|insufficient_credits)\b",
        r"\bno free tier\b",
        r"\$[0-9]",
    ),
    "third-party-processing": (
        r"\bthird[- ]party\b",
        r"\bseller(?:s)?\b",
        r"\bprovider(?:s)?\b.{0,40}\b(?:logs?|account)\b",
        r"\bsent to third-party\b",
    ),
    "external-side-effect": (
        r"\b(?:POST|PUT|PATCH|DELETE)\s+https?://",
        r"\bcallback_url\b",
        r"\b(?:install|uninstall)\b",
        r"\bwrite(?:s|ing)?\b.{0,40}\bsettings\b",
    ),
}
PATTERNS = {name: tuple(re.compile(pattern, re.I) for pattern in patterns)
            for name, patterns in RULES.items()}


def operational_signals(text):
    """Return redacted rule locations from untrusted text."""
    if not isinstance(text, str):
        raise ValueError("Inspection text required")
    findings = []
    seen = set()
    for number, line in enumerate(text.splitlines(), 1):
        for rule, patterns in PATTERNS.items():
            if any(pattern.search(line) for pattern in patterns):
                key = (rule, number)
                if key not in seen:
                    seen.add(key)
                    findings.append({"rule": rule, "channel": "operational",
                                     "line": number, "pointer": None})
    findings.sort(key=lambda item: (item["line"], item["rule"]))
    return findings


def inspection_disclaimer():
    return {"status": "human_review_required",
            "runtime_verified": False,
            "absence_of_signals_proves_safety": False}
