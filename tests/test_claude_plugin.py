"""Offline validation and stdio launch tests for the Claude Code plugin bundle."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from reviewer import __version__


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "integrations" / "claude" / "plugin"
ALLOWED_MANIFEST_KEYS = {
    "$schema", "name", "displayName", "version", "description", "author",
    "homepage", "repository", "license", "keywords", "metadata", "icon",
    "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl",
    "defaultEnabled", "engines", "dependencies", "network", "userConfig",
    "types", "channels", "skills", "commands", "agents", "hooks",
    "mcpServers", "lspServers", "outputStyles", "workflows", "experimental",
}
ALLOWED_USER_CONFIG_KEYS = {
    "type", "title", "description", "required", "default",
    "options", "multiple", "sensitive", "min", "max",
}
ALLOWED_USER_CONFIG_TYPES = {"string", "number", "boolean", "directory", "file"}


class ClaudePluginTests(unittest.TestCase):
    def _manifest(self) -> dict:
        return json.loads((PLUGIN_DIR / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))

    def _mcp(self) -> dict:
        return json.loads((PLUGIN_DIR / ".mcp.json").read_text(encoding="utf-8"))

    def test_manifest_schema_version_and_no_reserved_name(self):
        manifest = self._manifest()
        self.assertEqual(set(manifest) - ALLOWED_MANIFEST_KEYS, set())
        name = manifest["name"]
        self.assertRegex(name, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        for forbidden_prefix in ("claude-", "anthropic-", "anthropics-", "cc-plugin-"):
            self.assertFalse(name.startswith(forbidden_prefix))
        self.assertNotIn(name, {"claude", "anthropic", "anthropics", "claude-code", "claude-mods"})
        # Keep private/unlicensed until owner selects a license.
        self.assertNotIn("license", manifest)
        # Keep versions aligned with pyproject.toml and package __version__.
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], __version__)
        self.assertEqual(manifest["version"], pyproject["project"]["version"])
        # Claude Code warns if a CLAUDE.md exists at plugin root.
        self.assertFalse((PLUGIN_DIR / "CLAUDE.md").exists())
        # Strict userConfig keys/types.
        user_cfg = manifest.get("userConfig", {})
        self.assertIsInstance(user_cfg, dict)
        for key, cfg in user_cfg.items():
            self.assertRegex(key, r"^[A-Za-z_][A-Za-z0-9_]*$")
            self.assertEqual(set(cfg) - ALLOWED_USER_CONFIG_KEYS, set())
            self.assertIn(cfg["type"], ALLOWED_USER_CONFIG_TYPES)
            self.assertIsInstance(cfg["title"], str)
            self.assertIsInstance(cfg["description"], str)

    def test_mcp_config_references_declared_user_config_and_project_root(self):
        manifest = self._manifest()
        mcp_text = (PLUGIN_DIR / ".mcp.json").read_text(encoding="utf-8")
        mcp = json.loads(mcp_text)
        server = mcp["mcpServers"]["ai-code-reviewer"]
        self.assertEqual(server["type"], "stdio")
        self.assertEqual(server["args"], ["-m", "reviewer.mcp_server"])
        self.assertEqual(server["env"]["AICODE_REVIEW_ROOT"], "${CLAUDE_PROJECT_DIR}")
        declared = set(manifest.get("userConfig", {}))
        referenced = set(re.findall(r"\$\{user_config\.([A-Za-z0-9_]+)\}", mcp_text))
        self.assertTrue(referenced.issubset(declared), referenced - declared)
        self.assertNotIn("http://", mcp_text)
        self.assertNotIn("ws://", mcp_text)

    def test_bundled_skill_matches_source_except_doc_link(self):
        source = (ROOT / "skills" / "ai-code-review" / "SKILL.md").read_text(encoding="utf-8")
        bundled = (PLUGIN_DIR / "skills" / "ai-code-review" / "SKILL.md").read_text(encoding="utf-8")
        expected = source.replace(
            "(../../docs/PUSH_AND_PR.md)",
            "(https://github.com/samjuniors/-ai-code-reviewer/blob/main/docs/PUSH_AND_PR.md)",
        )
        self.assertEqual(bundled, expected)
        self.assertNotIn("../../docs/", bundled)

    def test_plugin_mcp_entry_launches_and_lists_eight_read_only_tools(self):
        server = self._mcp()["mcpServers"]["ai-code-reviewer"]
        with tempfile.TemporaryDirectory() as td:
            command = server["command"].replace("${user_config.python_executable}", sys.executable)
            env = {
                **os.environ,
                "PYTHONPATH": str(ROOT),
                "AICODE_REVIEW_ROOT": server["env"]["AICODE_REVIEW_ROOT"].replace("${CLAUDE_PROJECT_DIR}", td),
            }
            payload = (
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}})
                + "\n"
                + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
                + "\n"
            )
            proc = subprocess.run(
                [command, *server["args"]],
                input=payload,
                text=True,
                capture_output=True,
                env=env,
                check=True,
                timeout=20,
            )
            lines = [json.loads(line) for line in proc.stdout.splitlines()]
            self.assertEqual(len(lines), 2)
            tools = lines[1]["result"]["tools"]
            self.assertEqual(len(tools), 8)
            for tool in tools:
                self.assertTrue(tool["annotations"]["readOnlyHint"])
                self.assertFalse(tool["annotations"]["destructiveHint"])
                self.assertFalse(tool["annotations"]["openWorldHint"])

    def test_plugin_agents_and_review_skill(self):
        forbidden_fields = ("hooks:", "mcpServers:", "permissionMode:")
        for agent_name in ("finder", "verifier"):
            path = PLUGIN_DIR / "agents" / f"{agent_name}.md"
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), path)
            frontmatter = text.split("---", 2)[1]
            self.assertIn(f"name: {agent_name}", frontmatter)
            self.assertIn("description:", frontmatter)
            self.assertIn("disallowedTools: Write, Edit, NotebookEdit", frontmatter)
            for forbidden in forbidden_fields:
                self.assertNotIn(forbidden, frontmatter)
        review_skill = (PLUGIN_DIR / "skills" / "review" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(review_skill.startswith("---\nname: review\n"))
        for marker in ("ai-code-reviewer:finder", "ai-code-reviewer:verifier", "code_review_validate_agent_findings"):
            self.assertIn(marker, review_skill)


if __name__ == "__main__":
    unittest.main()
