"""Cross-host packaging and configuration structure checks (offline)."""
import json
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class IntegrationManifestTests(unittest.TestCase):
    def test_python_entry_points(self):
        config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(config["project"]["requires-python"], ">=3.11")
        self.assertEqual(config["project"]["dependencies"], [])
        scripts = config["project"]["scripts"]
        self.assertEqual(scripts["ai-code-reviewer"], "reviewer.cli:main")
        self.assertEqual(scripts["ai-code-reviewer-mcp"], "reviewer.mcp_server:main")

    def test_codex_toml_uses_project_boundary(self):
        doc = tomllib.loads((ROOT / "integrations/codex/config.toml.example").read_text(encoding="utf-8"))
        entry = doc["mcp_servers"]["ai-code-reviewer"]
        self.assertIn("AICODE_REVIEW_ROOT", entry["env"])
        self.assertEqual(entry["args"], ["-m", "reviewer.mcp_server"])

    def test_claude_and_antigravity_configs(self):
        for host, filename in [
            ("claude", ".mcp.json.example"),
            ("antigravity", "mcp_config.json.example"),
        ]:
            with self.subTest(host=host):
                doc = json.loads((ROOT / "integrations" / host / filename).read_text(encoding="utf-8"))
                tool = doc["mcpServers"]["ai-code-reviewer"]
                self.assertEqual(tool["args"], ["-m", "reviewer.mcp_server"])
                self.assertIn("AICODE_REVIEW_ROOT", tool["env"])
                self.assertTrue(tool["command"].startswith("/ABSOLUTE/PATH"))

    def test_skill_is_standalone_and_non_destructive(self):
        skill = (ROOT / "skills/ai-code-review/SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: ai-code-review\n"))
        self.assertIn("code_review_orbit_gate", skill)
        self.assertIn("read-only", skill)
        self.assertIn("when Orbit is not installed", skill)


if __name__ == "__main__":
    unittest.main()
