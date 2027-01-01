"""Checks that the skill and its agents fit together."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "build" / "SKILL.md"
AGENTS = sorted((ROOT / "agents").glob("*.md"))


def read(path):
    return path.read_text(encoding="utf-8")


def frontmatter(path):
    block = read(path).split("---\n")[1]
    return dict(line.split(": ", 1) for line in block.splitlines())


def anchor(heading):
    return heading.lower().replace(" ", "-")


class TestAgents(unittest.TestCase):
    def test_skill_uses_exactly_the_agents_that_exist(self):
        used = set(re.findall(r"`feature:([a-z-]+)`", read(SKILL)))
        self.assertEqual(used, {agent.stem for agent in AGENTS})

    def test_frontmatter(self):
        for agent in AGENTS:
            with self.subTest(agent.name):
                fields = frontmatter(agent)
                self.assertEqual(fields["name"], agent.stem)
                # Exploring is mostly reading. Designs and reviews need the session's model.
                model = "sonnet" if agent.stem == "explorer" else "inherit"
                self.assertEqual(fields["model"], model)
                # Otherwise Claude would start them outside of the workflow.
                self.assertIn("/feature:build", fields["description"])

    def test_agents_have_no_tools_that_edit_files(self):
        for agent in AGENTS:
            with self.subTest(agent.name):
                tools = set(frontmatter(agent)["tools"].split(", "))
                self.assertLessEqual(tools, {"Read", "Grep", "Glob", "Bash"})


class TestSkill(unittest.TestCase):
    def test_only_the_user_starts_it(self):
        self.assertEqual(frontmatter(SKILL)["disable-model-invocation"], "true")

    def test_linked_files_exist(self):
        links = re.findall(r"\]\(([^)#]+)\)", read(SKILL))
        self.assertTrue(links)
        for link in links:
            with self.subTest(link):
                self.assertTrue((SKILL.parent / link).is_file())

    def test_reference_contents_match_its_sections(self):
        text = read(SKILL.parent / "references" / "questions.md")
        listed = re.findall(r"\]\(#([a-z-]+)\)", text)
        sections = [anchor(heading) for heading in re.findall(r"(?m)^## (.+)$", text)]
        self.assertEqual(listed, sections)


if __name__ == "__main__":
    unittest.main()
