"""Checks that every plugin follows the standards in CONTRIBUTING.md."""

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = sorted(p.parent.parent for p in ROOT.glob("plugins/*/.claude-plugin/plugin.json"))
SKILLS = sorted(ROOT.glob("plugins/*/skills/*/SKILL.md"))


def read(path):
    return path.read_text(encoding="utf-8")


def frontmatter(path):
    block = read(path).split("---\n")[1]
    return dict(line.split(": ", 1) for line in block.splitlines())


class TestPlugins(unittest.TestCase):
    def test_finds_plugins_and_skills(self):
        self.assertTrue(PLUGINS)
        self.assertTrue(SKILLS)

    def test_registered_and_documented(self):
        marketplace = json.loads(read(ROOT / ".claude-plugin" / "marketplace.json"))
        listed = {plugin["name"] for plugin in marketplace["plugins"]}
        self.assertEqual(listed, {p.name for p in PLUGINS})
        ci = read(ROOT / ".github" / "workflows" / "ci.yml")
        for plugin in PLUGINS:
            with self.subTest(str(plugin.relative_to(ROOT))):
                self.assertIn(f"(plugins/{plugin.name})", read(ROOT / "README.md"))
                self.assertIn(f'"{plugin.name}"', ci)

    def test_names_and_versions_match(self):
        for plugin in PLUGINS:
            with self.subTest(str(plugin.relative_to(ROOT))):
                manifest = json.loads(read(plugin / ".claude-plugin" / "plugin.json"))
                project = read(plugin / "pyproject.toml")
                self.assertEqual(manifest["name"], plugin.name)
                self.assertIn(f'\nname = "claude-{plugin.name}"\n', project)
                self.assertIn(f'\nversion = "{manifest["version"]}"\n', project)

    def test_readme_sections(self):
        for plugin in PLUGINS:
            with self.subTest(str(plugin.relative_to(ROOT))):
                text = read(plugin / "README.md")
                for section in ("Install", "Privacy", "Troubleshooting", "Develop", "License"):
                    self.assertRegex(text, rf"(?m)^## {section}")

    def test_skills_instead_of_commands(self):
        for plugin in PLUGINS:
            with self.subTest(str(plugin.relative_to(ROOT))):
                self.assertFalse((plugin / "commands").exists())
                self.assertTrue(list(plugin.glob("skills/*/SKILL.md")))

    def test_git_ignores_no_skill(self):
        """A skill named like build output, such as build, would be missing after installing."""
        for skill in SKILLS:
            with self.subTest(str(skill.relative_to(ROOT))):
                command = ["git", "check-ignore", "--no-index", "-q", str(skill)]
                self.assertEqual(subprocess.run(command, cwd=ROOT).returncode, 1)

    def test_skill_frontmatter(self):
        for skill in SKILLS:
            with self.subTest(str(skill.relative_to(ROOT))):
                fields = frontmatter(skill)
                self.assertEqual(fields["name"], skill.parent.name)
                self.assertTrue(fields["description"])
                if "disable-model-invocation" not in fields:
                    self.assertIn("Use when", fields["description"])

    def test_skills_allow_only_their_own_scripts(self):
        for skill in SKILLS:
            with self.subTest(str(skill.relative_to(ROOT))):
                allowed = frontmatter(skill).get("allowed-tools", "")
                self.assertNotRegex(allowed, r"\b(Bash|Edit|Write)(,|$)")

    def test_plugin_root_has_braces(self):
        """Claude Code only fills in the form with braces."""
        for skill in SKILLS:
            with self.subTest(str(skill.relative_to(ROOT))):
                self.assertNotRegex(read(skill), r"\$CLAUDE_PLUGIN_ROOT|env:CLAUDE_PLUGIN_ROOT")

    def test_commands_do_not_share_shell_variables(self):
        """Claude runs each command in a fresh shell, where they would be empty."""
        for skill in SKILLS:
            with self.subTest(str(skill.relative_to(ROOT))):
                for block in re.findall(r"```bash\n(.*?)```", read(skill), re.DOTALL):
                    used = set(re.findall(r"\$\{?([A-Za-z_]\w*)", block)) - {"CLAUDE_PLUGIN_ROOT"}
                    self.assertEqual(used, set())


if __name__ == "__main__":
    unittest.main()
