"""Release preflight must not self-certify legal, CI or model gates."""
from __future__ import annotations

import runpy
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
inspect = runpy.run_path(str(ROOT / "tools" / "release_preflight.py"))["inspect"]


class ReleasePreflightTests(unittest.TestCase):
    def test_release_metadata_is_complete_but_cannot_self_authorize(self):
        report = inspect(ROOT)
        self.assertEqual(report["status"], "METADATA_COMPLETE_EXTERNAL_GATES_PENDING")
        self.assertTrue(all(report["source_checks"].values()))
        self.assertFalse(report["release_authorized"])
        self.assertFalse(report["visibility_change_authorized"])
        self.assertFalse(report["claim_public_ready"])
        self.assertTrue(report["external_gates_not_verified_by_preflight"])

    def test_private_dev_build_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("pyproject.toml", "README.md", "SECURITY.md",
                         "CHANGELOG.md", "reviewer/__init__.py",
                         "integrations/claude/plugin/.claude-plugin/plugin.json",
                         "docs/PRIVACY.md", "docs/RELEASE_CHECKLIST.md",
                         "tools/validate_fixtures.py",
                         "tests/test_public_safety.py"):
                target = root / name
                target.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(ROOT / name, target)

            config = (root / "pyproject.toml").read_text(encoding="utf-8")
            config = config.replace('version = "0.1.0"', 'version = "0.1.0.dev0"')
            config = config.replace('license = "MIT"\n', '')
            (root / "pyproject.toml").write_text(config, encoding="utf-8")
            module = root / "reviewer" / "__init__.py"
            module.write_text(module.read_text(encoding="utf-8").replace(
                '0.1.0', '0.1.0.dev0'), encoding="utf-8")
            plugin = root / "integrations/claude/plugin/.claude-plugin/plugin.json"
            plugin.write_text(plugin.read_text(encoding="utf-8").replace(
                '0.1.0', '0.1.0.dev0'), encoding="utf-8")
            report = inspect(root)
            self.assertEqual(report["status"], "BLOCKED")
            self.assertFalse(report["source_checks"]["publishable_version"])
            self.assertFalse(report["source_checks"]["license_selected"])
            self.assertFalse(report["release_authorized"])

    def test_even_complete_metadata_cannot_certify_external_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("pyproject.toml", "README.md", "SECURITY.md",
                         "CHANGELOG.md", "reviewer/__init__.py",
                         "integrations/claude/plugin/.claude-plugin/plugin.json",
                         "docs/PRIVACY.md", "docs/RELEASE_CHECKLIST.md",
                         "tools/validate_fixtures.py",
                         "tests/test_public_safety.py"):
                target = root / name
                target.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(ROOT / name, target)

            (root / "LICENSE").write_text(
                "Synthetic test-only placeholder, not a public grant. " * 6,
                encoding="utf-8")
            report = inspect(root)
            self.assertEqual(report["status"], "METADATA_COMPLETE_EXTERNAL_GATES_PENDING")
            self.assertTrue(all(report["source_checks"].values()))
            self.assertFalse(report["release_authorized"])
            self.assertFalse(report["visibility_change_authorized"])
            self.assertTrue(report["external_gates_not_verified_by_preflight"])

    def test_plugin_version_drift_blocks_preflight(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("pyproject.toml", "README.md", "SECURITY.md",
                         "CHANGELOG.md", "reviewer/__init__.py",
                         "integrations/claude/plugin/.claude-plugin/plugin.json",
                         "docs/PRIVACY.md", "docs/RELEASE_CHECKLIST.md",
                         "tools/validate_fixtures.py",
                         "tests/test_public_safety.py"):
                target = root / name
                target.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(ROOT / name, target)

            plugin = root / "integrations/claude/plugin/.claude-plugin/plugin.json"
            plugin.write_text(plugin.read_text(encoding="utf-8").replace(
                '"0.1.0"', '"0.1.9"'), encoding="utf-8")
            report = inspect(root)
            self.assertEqual(report["status"], "BLOCKED")
            self.assertFalse(report["source_checks"]["version_consistent"])

    def test_missing_root_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = inspect(Path(tmp))
        self.assertEqual(report["status"], "BLOCKED")
        self.assertFalse(report["release_authorized"])


if __name__ == "__main__":
    unittest.main()
