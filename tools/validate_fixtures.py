#!/usr/bin/env python3
"""Offline validation of metadata-only PR fixtures and clean controls; never fetches or runs external code."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

BENCHMARKS_DIR = Path(__file__).resolve().parents[1] / "benchmarks"
DEFAULT_FILE = BENCHMARKS_DIR / "cases.json"
DEFAULT_CONTROLS_FILE = BENCHMARKS_DIR / "controls.json"
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
ID_PATTERN = re.compile(r"^V[0-9]{2}$")
CONTROL_ID_PATTERN = re.compile(r"^C[0-9]{2}$")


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


def validate_controls(document: Any) -> list[str]:
    """Validate synthetic clean-change negative controls offline."""
    errors: list[str] = []
    if not isinstance(document, dict):
        return ["controls root must be an object"]
    if document.get("schema_version") != "1.0":
        errors.append("controls schema_version must equal 1.0")
    controls = document.get("controls")
    if not isinstance(controls, list) or not controls:
        return errors + ["controls must be a non-empty array"]
    seen_ids: set[str] = set()
    for i, ctrl in enumerate(controls):
        p = f"controls[{i}]"
        if not isinstance(ctrl, dict):
            errors.append(f"{p} must be an object")
            continue
        cid = ctrl.get("id")
        if not isinstance(cid, str) or not CONTROL_ID_PATTERN.fullmatch(cid):
            errors.append(f"{p}.id must match C##")
        elif cid in seen_ids:
            errors.append(f"{p}.id duplicate: {cid}")
        else:
            seen_ids.add(cid)
        if not isinstance(ctrl.get("language"), str) or not ctrl["language"].strip():
            errors.append(f"{p}.language is required")
        if not isinstance(ctrl.get("scenario"), str) or not ctrl["scenario"].strip():
            errors.append(f"{p}.scenario is required")
        if ctrl.get("expected_findings") != []:
            errors.append(f"{p}.expected_findings must be an empty array")
        files = ctrl.get("files")
        if not isinstance(files, dict) or not files:
            errors.append(f"{p}.files must be a non-empty mapping")
            continue
        changed = False
        for rel_path, spec in files.items():
            if not isinstance(rel_path, str) or not rel_path or rel_path.startswith("/") or ".." in rel_path.split("/"):
                errors.append(f"{p}.files invalid relative path")
                continue
            if not isinstance(spec, dict) or not isinstance(spec.get("base"), str) or not isinstance(spec.get("head"), str):
                errors.append(f"{p}.files[{rel_path}] must contain string base and head")
                continue
            if spec["base"] != spec["head"]:
                changed = True
        if not changed:
            errors.append(f"{p}.files must modify at least one file between base and head")
    return errors


def main() -> int:
    try:
        document = json.loads(DEFAULT_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Fixture read failed: {exc}")
        return 1
    errors = validate_cases(document)
    controls_count = 0
    if DEFAULT_CONTROLS_FILE.is_file():
        try:
            controls_doc = json.loads(DEFAULT_CONTROLS_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Controls read failed: {exc}")
            return 1
        errors.extend(validate_controls(controls_doc))
        if isinstance(controls_doc, dict) and isinstance(controls_doc.get("controls"), list):
            controls_count = len(controls_doc["controls"])
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    msg = f"OK: {len(document['cases'])} pinned PR fixture records"
    if controls_count:
        msg += f" and {controls_count} clean-change controls"
    print(f"{msg} validated (offline).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
