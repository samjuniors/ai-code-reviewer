#!/usr/bin/env python3
"""Offline validation of metadata-only PR fixtures; never fetches or runs external code."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

DEFAULT_FILE = Path(__file__).resolve().parents[1] / "benchmarks" / "cases.json"
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
ID_PATTERN = re.compile(r"^V[0-9]{2}$")


def validate_cases(document: Any) -> list[str]:
    """Return human-readable errors; no network or side effects."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["root must be an object"]
    if document.get("schema_version") != "1.0":
        errors.append("schema_version must equal 1.0")
    cases = document.get("cases")
    if not isinstance(cases, list) or not cases:
        return errors + ["cases must be a non-empty array"]
    seen_ids: set[str] = set()
    seen_prs: set[str] = set()
    for i, case in enumerate(cases):
        p = f"cases[{i}]"
        if not isinstance(case, dict):
            errors.append(f"{p} must be an object")
            continue
        case_id = case.get("id")
        repo = case.get("repo")
        pr_number = case.get("pr_number")
        url = case.get("pr_url")
        if not isinstance(case_id, str) or not ID_PATTERN.fullmatch(case_id):
            errors.append(f"{p}.id must match V##")
        elif case_id in seen_ids:
            errors.append(f"{p}.id duplicate: {case_id}")
        else:
            seen_ids.add(case_id)
        if not isinstance(repo, str) or not REPO_PATTERN.fullmatch(repo):
            errors.append(f"{p}.repo must be owner/name")
        if type(pr_number) is not int or pr_number < 1:
            errors.append(f"{p}.pr_number must be a positive integer")
        if isinstance(repo, str) and type(pr_number) is int:
            expected = f"https://github.com/{repo}/pull/{pr_number}"
            if url != expected:
                errors.append(f"{p}.pr_url must equal {expected}")
            elif url in seen_prs:
                errors.append(f"{p}.pr_url duplicate: {url}")
            else:
                seen_prs.add(url)
        for name in ("base_sha", "head_sha"):
            sha = case.get(name)
            if not isinstance(sha, str) or not SHA_PATTERN.fullmatch(sha):
                errors.append(f"{p}.{name} must be a 40-char lowercase git SHA")
        if case.get("base_sha") == case.get("head_sha"):
            errors.append(f"{p} base_sha and head_sha must differ")
        for name in ("changed_lines", "files_changed"):
            value = case.get(name)
            if type(value) is not int or value <= 0:
                errors.append(f"{p}.{name} must be positive integer")
        if not isinstance(case.get("language"), str) or not case["language"].strip():
            errors.append(f"{p}.language is required")
        if not isinstance(case.get("scenario"), str) or not case["scenario"].strip():
            errors.append(f"{p}.scenario is required")
    return errors


def main() -> int:
    try:
        document = json.loads(DEFAULT_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Fixture read failed: {exc}")
        return 1
    errors = validate_cases(document)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(f"OK: {len(document['cases'])} pinned PR fixture records validated (offline).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
