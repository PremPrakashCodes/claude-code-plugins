# kickoff

Set up new projects in [Claude Code](https://claude.com/claude-code) the same careful way every
time, from the first idea to a project that runs.

```text
> /kickoff:new an API for booking climbing routes, in Python

Claude looks at your folder and tools, asks what it needs to know, and shows a plan.
You agree, and it builds the project, runs every check, and tells you how to start.
```

## Install

From within Claude Code:

```text
/plugin install kickoff --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

Requires Python 3.8+ on your PATH. Your project can use any language. `git` is optional; without it,
Claude can't check what would be committed.

## Use

| Command                                           | What happens                               |
| ------------------------------------------------- | ------------------------------------------ |
| `/kickoff:new`                                    | Claude asks what you want to build         |
| `/kickoff:new a recipe app with login`            | Claude suggests a stack that fits          |
| `/kickoff:new a CLI in Go that renames photos`    | Claude uses the stack you name             |
| `/kickoff:new a blog in ./site, don't ask me`     | Claude shows the plan and continues        |

You can also just say that you want to start a new project.

## How It Works

1. **Requirements:** what it is for, what the first version needs, and what is already fixed.
2. **Stack:** the smallest one that does the job, with a reason for each choice and current versions.
3. **Plan:** stack, structure, tools, and assumptions on one screen. Nothing is created before you
   agree.
4. **Structure:** made with the framework's official generator, without demo code, plus one small
   working part with a test.
5. **Dependencies and configuration:** lockfile, linter, formatter, types, tests, `.env.example`,
   CI, and a README.
6. **Check:** in a fresh copy with only the files that git would commit, Claude installs, tests,
   builds, and starts the project. Then it looks for common mistakes:
   secrets or generated folders that git would commit, missing or double lockfiles, nested
   repositories, and leftover template text.
7. **Handover:** how to start, what was checked, and what is left for you.

The setup fits the size of the project, so a small tool gets less than a service for a team. If the
folder already has code, Claude stops and offers to add only what is missing.

Claude doesn't overwrite existing files. It makes a first commit only if that was in the plan, and
doesn't push or deploy unless you ask.

## Your Own Standards

To get your preferred stack and rules every time, write them in `~/.claude/CLAUDE.md`, for example:

```text
For new projects: pnpm, Biome, and PostgreSQL. CI runs on GitHub Actions.
```

## Privacy

The plugin's script runs on your computer, never changes your project, and sends nothing itself. For
the final check it copies the project to a temporary folder, which Claude deletes afterwards. What it
prints, such as file names and tool versions, becomes part of your Claude Code conversation. It
reports files that may hold secrets by name, and never prints what is in them.

Creating a project uses the network: generators and package managers download from their registries,
and Claude may look up documentation. Some generators send usage statistics to their makers.

## Troubleshooting

- **A tool is "not found" although you have it:** version managers such as nvm may add it only to
  your shell. Claude checks there too; if it still fails, tell Claude how you start the tool.
- **A generator hangs:** it is probably waiting for an answer. Stop it, and ask Claude to pass the
  choices as options.
- **You want another stack:** say so when you see the plan, or later, before much code exists.
- See exactly what Claude is given, from a clone of this repository:
  `python3 plugins/kickoff/src/kickoff.py look`, or `check` with the folder of any project.

## Develop

```bash
cd plugins/kickoff
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
claude --plugin-dir .   # try it in a session
```

| Module                            | Responsibility                                        |
| --------------------------------- | ----------------------------------------------------- |
| `skills/new/SKILL.md`             | The workflow that Claude follows                      |
| `skills/new/references/stacks.md` | Default stacks, generators, tools, and layouts        |
| `scaffold/look.py`                | Describes the folder and the tools on this computer   |
| `scaffold/check.py`               | Finds common mistakes in the finished project         |
| `scaffold/fresh.py`               | Copies what git would commit, for a clean test run    |
| `scaffold/git.py`                 | Asks git which files it would commit                  |
| `scaffold/cli.py`                 | Runs one of these commands and prints the result      |

## License

MIT. See [LICENSE](LICENSE).
