"""Conservative, evidence-labelled static rule set."""
from __future__ import annotations
import re
from .gitdiff import DiffSnapshot
from .model import Finding

PRIVATE_KEY = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----")
AWS_ID = re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")
# High-confidence provider token shapes; deliberately not a generic secret heuristic.
MORE_SECRETS = re.compile(
    r"(?:github_pat_[A-Za-z0-9_]{20,}|gh[opurs]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,})"
)
SHELL_TRUE = re.compile(r"\bshell\s*=\s*True\b")
VERIFY_FALSE = re.compile(r"\bverify\s*=\s*False\b")

def check_added_lines(changes: DiffSnapshot) -> list[Finding]:
    findings: list[Finding] = []
    for added in changes.added_lines:
        matches: list[tuple[str, str, str]] = []
        if PRIVATE_KEY.search(added.text) or AWS_ID.search(added.text) or MORE_SECRETS.search(added.text):
            matches.append(("SEC001", "high", "Possible credential or private-key material added"))
        if added.path.endswith(".py") and SHELL_TRUE.search(added.text):
            matches.append(("PY001", "medium", "Python shell=True requires command-injection review"))
        if added.path.endswith(".py") and VERIFY_FALSE.search(added.text):
            matches.append(("PY002", "high", "Python TLS verification disabled on an added line"))
        for rule, severity, summary in matches:
            # Do not echo source text: it may contain a detected credential.
            findings.append(Finding(
                rule_id=rule, severity=severity, summary=summary,
                path=added.path, line=added.number,
                evidence=f"Added line {added.number} matches static rule {rule}; contents withheld",
                verification_status="static_evidence",
            ))
    return findings
