# standup

Write your daily standup or weekly summary from what you did: your git commits and your
[Claude Code](https://claude.com/claude-code) sessions, across all your projects.

```text
Done:
- Fixed the login bug on shop, people were getting logged out after a token refresh
- Search page is up on blog

In Progress:
- Cart totals with discounts on shop, not committed yet

Blocked:
- None
```

The lines are short and casual. If your team uses another format, ask for it:
`/standup:standup as one short paragraph`.

## Install

From within Claude Code:

```text
/plugin install standup --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
/standup:standup
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

Requires `git` and Python 3.8+ on your PATH.

## Use

| Command                                       | Covers                                                       |
| --------------------------------------------- | ------------------------------------------------------------ |
| `/standup:standup`                            | Since the previous working day. On Monday, that is Friday.   |
| `/standup:standup today`                      | Today.                                                       |
| `/standup:standup yesterday`                  | Yesterday only.                                              |
| `/standup:standup week`                       | The last 7 days.                                             |
| `/standup:standup 3d`                         | The last 3 days.                                             |
| `/standup:standup 2026-01-31`                 | Since that date.                                             |
| `/standup:standup week here`                  | Only the current project.                                    |
| `/standup:standup today for Slack, in German` | Anything else you add shapes the text.                       |

The update is only shown to you. Nothing is posted anywhere.

## What It Reads

- **Commits** you made on any local branch, matched by the `user.email` git uses in that
  repository. Merge commits are left out. If you also commit with another address, add it:
  `/standup:standup week, also count me@work.com`.
- **Changes you have not committed yet**: the names of the changed files, not their content.
  A project with no commits or sessions in the period still shows up if one of those files
  changed in the last 7 days, or in the period if that is longer.
- **Claude Code sessions**: the title, every prompt you typed (long ones are shortened), and the
  start of Claude's last reply. This covers work that has no commit, such as research.

It looks in the current folder and in every project you have used Claude Code in. Projects
in temporary folders are skipped.

## Privacy

The script runs on your computer and sends nothing itself. Its report becomes part of your
Claude Code conversation, like any file Claude reads. It can include prompts and file names
from **all** your projects, so add `here` when one project should not see the others, and
read the update before you share it.

## Troubleshooting

- **Commits are missing:** check `git config user.email` in that repository. Commits merged
  on GitHub can carry a different address. Work on a branch that exists only on the remote
  is not read.
- **A project is missing:** Claude Code has not been used in it, or its sessions were
  already cleaned up. Claude Code deletes old sessions after its `cleanupPeriodDays`
  setting, 30 days by default. Run the command from inside that project.
- See exactly what Claude is given, from a clone of this repository:
  `python3 plugins/standup/src/standup.py week`.

## Develop

```bash
cd plugins/standup
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
claude --plugin-dir .   # try it in a session
```

| Module                | Responsibility                                     |
| --------------------- | -------------------------------------------------- |
| `skills/standup/SKILL.md` | Tells Claude what to collect and how to write it   |
| `digest/period.py`    | Turns `week` or `3d` into a start and end time     |
| `digest/sessions.py`  | Reads Claude Code's session transcripts            |
| `digest/gitlog.py`    | Reads commits and uncommitted changes              |
| `digest/cli.py`       | Groups everything by project and prints the report |

## License

MIT. See [LICENSE](LICENSE).
