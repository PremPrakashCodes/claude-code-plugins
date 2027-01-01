# recall

Find answers from your past [Claude Code](https://claude.com/claude-code) sessions: how you
fixed that bug, which library you chose and why, or the command that worked.

```text
> /recall:find why were users logged out after an hour

The refresh token was stored in memory, so every deploy cleared it. You moved it to Redis
in session.ts.

From "Fix login timeout" in shop, 12 Jan 2026:
cd ~/code/shop && claude --resume 1a2b3c4d-...
```

## Install

From within Claude Code:

```text
/plugin install recall --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

Requires Python 3.8+ on your PATH. `git` is optional; with it, subfolders and worktrees of a
repository count as one project.

## Use

| Command                                         | Searches                         |
| ----------------------------------------------- | -------------------------------- |
| `/recall:find why did we pick Postgres`         | Past sessions of this project    |
| `/recall:find the ffmpeg command, all projects` | Every project                    |
| `/recall:find login bug last week`              | Only sessions from the last week |

You can also just ask, such as "how did we fix the login bug last week?". Claude can then
run the search by itself, after asking for your permission the first time.

Describe it in your own words. Claude picks the search terms and synonyms, opens the best
matches, and answers with the source and the command to resume that session.

## What It Searches

Your prompts, Claude's replies, and session titles. It does not search file contents,
command output, or what subagents wrote. The current session is left out.

Claude Code deletes old sessions, after 30 days by default. To keep a longer history, raise
`cleanupPeriodDays` in `~/.claude/settings.json`:

```json
{ "cleanupPeriodDays": 365 }
```

## Privacy

The search runs on your computer, keeps no index, and sends nothing itself. The matches it
prints become part of your Claude Code conversation, like any file Claude reads. Other
projects are only counted, never shown, unless you ask for all projects.

## Troubleshooting

- **Nothing found:** try a file name, an error message, or a word you remember from the
  answer. The result says how far back the search reached.
- **The resume command fails:** the project folder was moved or deleted. Sessions can only be
  resumed from the folder they started in.
- See exactly what Claude is given, from a clone of this repository:
  `python3 plugins/recall/src/recall.py login token`.

## Develop

```bash
cd plugins/recall
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
claude --plugin-dir .   # try it in a session
```

| Module                   | Responsibility                                          |
| ------------------------ | ------------------------------------------------------- |
| `skills/find/SKILL.md`   | Tells Claude how to search and how to answer            |
| `history/transcripts.py` | Splits session transcripts into questions and answers   |
| `history/search.py`      | Ranks them by the search terms, and cuts excerpts       |
| `history/cli.py`         | Chooses the projects to search and prints the results   |

## License

MIT. See [LICENSE](LICENSE).
