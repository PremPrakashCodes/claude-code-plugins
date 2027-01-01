# feature

Build features in [Claude Code](https://claude.com/claude-code) that fit the code you already have.
Claude explores first, asks what is unclear, and agrees on a design with you before it writes code.

```text
> /feature:build add rate limiting

Claude traces how requests flow through your code, asks who should be limited, and shows a design.
You agree, and it builds the feature, tests it, tries it out, and has it reviewed.
```

## Install

From within Claude Code:

```text
/plugin install feature --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

It works with any language. Git is optional, but makes the review more exact.

## Use

| Command                                                | What happens                             |
| ------------------------------------------------------ | ---------------------------------------- |
| `/feature:build`                                       | Claude asks what you want to build       |
| `/feature:build add caching`                           | Claude asks what is slow, and finds where |
| `/feature:build add CSV export, like the PDF export`   | Claude uses the feature you name as model |
| `/feature:build add dark mode, don't ask me`           | Claude decides, and explains it at the end |

It is made for large or risky features, where a design you approve and separate reviews are worth the
extra time and tokens. For a small feature, a bug, or a change of a few lines, just ask Claude as usual.
It starts only when you type the command. For a new project, use [kickoff](../kickoff).

## How It Works

1. **Understand:** what the feature does, how to tell that it works, and how big it is.
2. **Explore:** a similar feature, the code it will touch, and what can be reused.
3. **Ask:** only what the code can't answer and what would change the design, in one round.
4. **Design:** approach, files, tests, and assumptions on one screen. Nothing is changed before you
   agree, unless you said not to ask.
5. **Build:** in small steps with tests, after noting which tests already fail.
6. **Check:** tests, linter, and build, and then the feature itself, as its user would use it.
7. **Review:** separate reviewers look at the changes, unless the feature is small. Claude
   checks what they find, and fixes what is real.
8. **Handover:** what changed, what was checked, and what is left for you.

If the design has to change along the way, Claude asks you again. It doesn't commit, push, or deploy
unless you ask.

## The Agents

| Agent               | What it does                                                     |
| ------------------- | ---------------------------------------------------------------- |
| `feature:explorer`  | Traces how the existing code works and what could break          |
| `feature:architect` | Works out a design, and names its weak points                    |
| `feature:reviewer`  | Looks for problems in the finished feature that it can confirm   |

They have no tools for editing files and are told not to change your project, but they can run commands,
which follow your permission settings. The reviewer may run single tests. The architect and the
reviewer use the same model as your session, and the explorer uses Sonnet.

The bigger the feature, the more agents work on it: none for a small one, one reviewer for a
medium one, and up to five agents for a large one. More agents can find more, but also use more of your
limits.

## Your Own Rules

Claude follows the `CLAUDE.md` of your project. Write there what every feature needs, for example:

```text
Every new endpoint needs an integration test and an entry in docs/api.md.
```

## Privacy

The plugin is only instructions for Claude. It has no code that runs on your computer, and sends nothing
itself. The code that Claude and the agents read becomes part of your Claude Code conversation, as usual.

## Troubleshooting

- **It is too much for a small change:** say "keep it small", or ask Claude without the command.
- **You want another design:** say what should change when you see it. Nothing has been written yet.
- **It uses too many tokens:** say "without agents". Claude then does every step itself.
- **The command is missing:** run `/reload-plugins`, and check that `feature` is enabled in `/plugin`.

## Develop

```bash
cd plugins/feature
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
claude --plugin-dir .   # try it in a session
```

| File                                   | Responsibility                             |
| -------------------------------------- | ------------------------------------------ |
| `skills/build/SKILL.md`                | The workflow that Claude follows           |
| `skills/build/references/questions.md` | What is often forgotten, by kind of feature |
| `agents/`                              | The explorer, the architect, and the reviewer |

## License

MIT. See [LICENSE](LICENSE).
