# Claude Code Plugin Marketplace

A small, contributor-friendly [Claude Code](https://claude.com/claude-code)
plugin marketplace. Every plugin lives in its own directory under `plugins/`.

| Plugin                             | What it does                                                                                                             |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| [status-line](plugins/status-line) | Shows model, git, context usage, rate limits, cost, and live activity below your prompt.                                 |
| [notify](plugins/notify)           | Alerts you on the desktop, in Slack, Teams, or Telegram, or on your phone when Claude finishes or needs your permission. |
| [standup](plugins/standup)         | Writes your standup or weekly summary from your commits and Claude Code sessions.                                        |
| [recall](plugins/recall)           | Finds answers from your past Claude Code sessions, with the command to resume them.                                      |
| [duet](plugins/duet)               | Claude and OpenAI Codex work as a team, and each does what the other can't.                                              |
| [kickoff](plugins/kickoff)         | Sets up new projects step by step, from requirements and stack to a checked, running start.                              |
| [tidy](plugins/tidy)               | Safely frees disk space from caches, Docker, and old build files.                                                        |
| [feature](plugins/feature)         | Builds features step by step: explore, ask, design, build, test, and review.                                             |

## Install

In Claude Code, add this marketplace once:

```text
/plugin marketplace add PremPrakashCodes/claude-code-plugins
```

Then install the plugins you want, and reload:

```text
/plugin install status-line
/plugin install notify
/plugin install standup
/plugin install recall
/plugin install duet
/plugin install kickoff
/plugin install tidy
/plugin install feature
/reload-plugins
```

Finish with the setup commands. `standup`, `recall`, `duet`, `kickoff`, `tidy`, and `feature` need none:

```text
/status-line:setup
/notify:setup
```

All but `feature` need Python 3.8 or newer on your PATH. `status-line` can use
[`uv`](https://docs.astral.sh/uv/) instead. `duet` also needs the
[Codex CLI](https://developers.openai.com/codex/cli), logged in.

## status-line

A configurable HUD for your session:

```text
[Opus 5.5] | claude | git:(main*) | ctx ▰▱▱▱▱▱▱▱▱▱ 86k/1.0M | 5h: 6% (2h 17m) | 7d: 44% (3d 6h)
```

![status-line in a terminal](plugins/status-line/assets/status-line-preview.png)

An optional row shows what Claude is doing: the current todo, running subagents, and
tools.

```text
▸ Fix token refresh (1/3) | ◐ Explore: Find auth code (2m 15s) | ◐ Edit: auth.py | ✓ Read ×3
```

Choose a preset, theme, bar style, and segments with `/status-line:configure`.
[Read more](plugins/status-line/README.md).

## notify

Alerts for the moments you are needed, so you can look away while Claude works:

```text
Claude finished · shop          Claude needs you · shop
Worked for 4m 12s               Claude needs your permission to use Bash
```

- Desktop and sound work right away. On macOS, allow notifications once when asked.
- Add Slack, Microsoft Teams, Telegram, or your phone with `/notify:setup`.
- Check every channel with `/notify:test`.
- Alerts that leave your computer don't quote the conversation unless you turn that on.

[Read more](plugins/notify/README.md).

## standup

Your update, written from your commits and Claude Code sessions in every project:

```text
/standup:standup              # since the previous working day
/standup:standup week         # the last 7 days
/standup:standup today here   # only this project
```

[Read more](plugins/standup/README.md).

## recall

Answers from your past sessions, so you don't solve the same problem twice:

```text
/recall:find why did we pick Postgres
/recall:find the ffmpeg command, all projects
```

[Read more](plugins/recall/README.md).

## duet

Claude and Codex as a team. They split the work by what each can do, such as images for Codex,
ask each other for what they need, and review each other. Claude brings in Codex when it helps, or
when you ask:

```text
/duet:team build a landing page with a photo of a mountain lake at dawn
/duet:team find out why the login test fails now and then
```

[Read more](plugins/duet/README.md).

## kickoff

New projects, set up the same careful way every time. Claude works out what you need, suggests a
stack, and shows a plan. Once you agree, it builds the project, runs it, and checks it:

```text
/kickoff:new an API for booking climbing routes, in Python
/kickoff:new a recipe app with login
```

[Read more](plugins/kickoff/README.md).

## tidy

Disk space back from caches, Docker, and build files that can be made again, such as `node_modules`
in projects you haven't touched for months. You see the list first, and pick what goes:

```text
/tidy:storage
/tidy:storage docker
/tidy:storage ~/code unused for 90 days
```

[Read more](plugins/tidy/README.md).

## feature

Large features that fit the code you already have. Claude explores the codebase, asks what is unclear, and
shows a design. Once you agree, it builds the feature, tests it, and has it reviewed:

```text
/feature:build add caching
/feature:build add rate limiting
```

[Read more](plugins/feature/README.md).

## Update

In your terminal:

```bash
claude plugin marketplace update PremPrakashCodes
claude plugin update status-line@PremPrakashCodes
claude plugin update notify@PremPrakashCodes
claude plugin update standup@PremPrakashCodes
claude plugin update recall@PremPrakashCodes
claude plugin update duet@PremPrakashCodes
claude plugin update kickoff@PremPrakashCodes
claude plugin update tidy@PremPrakashCodes
claude plugin update feature@PremPrakashCodes
```

Then run `/reload-plugins` in any open session. After updating `status-line`, also run
`/status-line:setup` again to refresh its installed copy. Your settings are kept.

## Repository Layout

```text
.
|-- .claude-plugin/              # Marketplace manifest
|-- .github/                     # Issue templates, PR template, CI
|-- docs/                        # Architecture and maintainer docs
|-- plugins/
|   |-- duet/
|   |   |-- .claude-plugin/      # Plugin manifest
|   |   |-- skills/              # /duet:team
|   |   |-- src/duet/            # Runtime package
|   |   `-- tests/               # Unit tests
|   |-- feature/
|   |   |-- .claude-plugin/      # Plugin manifest
|   |   |-- agents/              # Explorer, architect, and reviewer
|   |   |-- skills/              # /feature:build
|   |   `-- tests/               # Unit tests
|   |-- kickoff/
|   |   |-- .claude-plugin/      # Plugin manifest
|   |   |-- skills/              # /kickoff:new
|   |   |-- src/scaffold/        # Runtime package
|   |   `-- tests/               # Unit tests
|   |-- notify/
|   |   |-- .claude-plugin/      # Plugin manifest, settings, and icon
|   |   |-- skills/              # /notify:setup and /notify:test
|   |   |-- hooks/               # Events that trigger an alert
|   |   |-- src/notifier/        # Runtime package
|   |   `-- tests/               # Unit tests
|   |-- recall/
|   |   |-- .claude-plugin/      # Plugin manifest
|   |   |-- skills/              # /recall:find
|   |   |-- src/history/         # Runtime package
|   |   `-- tests/               # Unit tests
|   |-- standup/
|   |   |-- .claude-plugin/      # Plugin manifest
|   |   |-- skills/              # /standup:standup
|   |   |-- src/digest/          # Runtime package
|   |   `-- tests/               # Unit tests
|   |-- status-line/
|   |   |-- .claude-plugin/      # Plugin manifest
|   |   |-- skills/              # /status-line:setup and /status-line:configure
|   |   |-- scripts/             # Cross-platform setup helpers
|   |   |-- src/hud/             # Runtime package
|   |   `-- tests/               # Unit tests
|   `-- tidy/
|       |-- .claude-plugin/      # Plugin manifest
|       |-- skills/              # /tidy:storage
|       |-- src/storage/         # Runtime package
|       `-- tests/               # Unit tests
|-- tests/                       # Checks that all plugins follow the standards
|-- CHANGELOG.md
|-- CODE_OF_CONDUCT.md
|-- CONTRIBUTING.md
|-- LICENSE
|-- Makefile
`-- README.md
```

Each plugin keeps its runtime code, tests, docs, and skills inside its own directory.
Register new plugins in
[`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json).

## Development

You need Python 3.8 or newer, `git`, and [ruff](https://docs.astral.sh/ruff/).

```bash
git clone git@github.com:PremPrakashCodes/claude-code-plugins.git
cd claude-code-plugins
python3 -m venv .venv
source .venv/bin/activate
# Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install ruff
make check
```

`make check` runs the tests, lint, and format check of every plugin. For one plugin, use
`make check PLUGINS=plugins/notify`. Run `make format` before opening a pull request.

Try a plugin without installing it:

```bash
python3 plugins/status-line/src/statusline.py --demo   # preview the HUD
claude --plugin-dir plugins/notify                     # start a session with notify
```

## Release

Claude Code installs plugins from the default branch, so pushing to `main` releases them.

1. Raise the version in the plugin's `.claude-plugin/plugin.json` and `pyproject.toml`.
   Without a new version, existing users don't get the update.
2. Add the change to [CHANGELOG.md](CHANGELOG.md).
3. Run `make check`.
4. Push to `main` after review.
5. Update the plugin in Claude Code and try it.

## Documentation

- [status-line](plugins/status-line/README.md) - options, themes, presets, and
  troubleshooting.
- [notify](plugins/notify/README.md) - channels, settings, privacy, and troubleshooting.
- [standup](plugins/standup/README.md) - periods, what it reads, and privacy.
- [recall](plugins/recall/README.md) - searching, what it covers, and privacy.
- [duet](plugins/duet/README.md) - how the two work together, what Codex may do, and privacy.
- [kickoff](plugins/kickoff/README.md) - the steps, your own standards, and privacy.
- [feature](plugins/feature/README.md) - the steps, the agents, and your own rules.
- [Architecture](docs/ARCHITECTURE.md) - project boundaries, runtime flow, and
  extension points.
- [Contributing](CONTRIBUTING.md) - local workflow, coding standards, and PR
  expectations.
- [Code of Conduct](CODE_OF_CONDUCT.md) - community standards.

## License

MIT. See [LICENSE](LICENSE).
