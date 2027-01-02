"""Offline, conservative public-release preflight.

A passing metadata preflight never authorizes publishing; human/legal and
external verification gates require independent evidence.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STABLE_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
VERSION_DECLARATION = re.compile(r'^__version__\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)

EXTERNAL_GATES = (
    "GitHub-hosted CI completed with a runner and green required steps",
    "Native Claude Code and Antigravity interoperability acceptance",
    "Real approved model review with measured accuracy and safe data handling",
    "Real provider/PR integration and permission-boundary acceptance",
    "Independent security review and validated privacy obligations",
    "Owner-approved licensing, release notes, support and distribution strategy",
)


def inspect(root: Path) -> dict[str, object]:
    """Validate local metadata only; never contact network or execute source."""
    root = root.expanduser().resolve()
    checks: dict[str, bool] = {}
    failures: list[str] = []
    try:
        pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        project = pyproject["project"]
        version = project["version"]
        package = (root / "reviewer" / "__init__.py").read_text(encoding="utf-8")
        match = VERSION_DECLARATION.search(package)
        plugin_manifest = json.loads(
            (root / "integrations" / "claude" / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")
        )
        checks["version_consistent"] = (
            isinstance(version, str)
            and match is not None
            and match.group(1) == version
            and isinstance(plugin_manifest, dict)
            and plugin_manifest.get("version") == version
        )
        checks["publishable_version"] = isinstance(version, str) and bool(STABLE_VERSION.fullmatch(version))
        checks["license_selected"] = (
            (root / "LICENSE").is_file()
            and (root / "LICENSE").stat().st_size > 100
            and isinstance(project.get("license"), str)
            and len(project["license"]) > 0
        )
        checks["package_identity"] = (
            project.get("name") == "samjuniors-ai-code-reviewer"
            and isinstance(project.get("requires-python"), str)
        )
    except (OSError, ValueError, TypeError, KeyError, tomllib.TOMLDecodeError):
        checks["version_consistent"] = False
        checks["publishable_version"] = False
        checks["license_selected"] = False
        checks["package_identity"] = False

    for name, relative in (
        ("readme_present", "README.md"),
        ("security_policy_present", "SECURITY.md"),
        ("changelog_present", "CHANGELOG.md"),
        ("privacy_notice_present", "docs/PRIVACY.md"),
        ("release_checklist_present", "docs/RELEASE_CHECKLIST.md"),
        ("fixture_validator_present", "tools/validate_fixtures.py"),
        ("test_suite_present", "tests/test_public_safety.py"),
    ):
        path = root / relative
        checks[name] = path.is_file() and path.stat().st_size > 0

    failures = [name for name, passed in checks.items() if not passed]
    return {
        "schema_version": "release-preflight-v1",
        "status": "BLOCKED" if failures else "METADATA_COMPLETE_EXTERNAL_GATES_PENDING",
        "source_checks": checks,
        "source_blockers": failures,
        "external_gates_not_verified_by_preflight": list(EXTERNAL_GATES),
        "release_authorized": False,
        "visibility_change_authorized": False,
        "claim_public_ready": False,
        "note": "Local metadata does not establish real model safety, GitHub CI, legal approval or production readiness.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Conservative offline release metadata audit")
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args(argv)
    result = inspect(args.root)
    print(json.dumps(result, indent=2))
    return 3 if result["source_blockers"] else 0


if __name__ == "__main__":
    sys.exit(main())
