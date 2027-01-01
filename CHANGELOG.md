# Changelog

All notable changes to this marketplace are documented here.

The format follows the spirit of [Keep a Changelog](https://keepachangelog.com/)
and plugin versions should follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `feature` 0.1.0: `/feature:build` explores the codebase, asks what is unclear, and agrees on a design
  with you. Then it builds the feature, tests it, and has it reviewed. It uses more agents for bigger
  features.

## 2027-01-02

### Added

- Icons for `duet`, `kickoff`, `recall`, `standup`, `status-line`, and `tidy`.
- Test prompts for `/status-line:configure`, and a CI job that sets up `status-line` on Windows.
- `tidy` 0.1.0: `/tidy:storage` finds developer and app caches, unused Docker data, the Trash, and build
  files of old projects, such as `node_modules`, and deletes what you pick. It can keep folders
  for good, and shows a history of what it deleted.

### Changed

- `duet` 0.1.3: asking Codex follows your permission settings, like `work`, because it sends files to
  OpenAI. Allow it in the prompt if you don't want to be asked again.
- The plugin READMEs install in one step, with `--marketplace`.
- `duet` 0.1.2, `kickoff` 0.1.1, `notify` 0.2.3, `recall` 0.1.2, `standup` 0.2.2, and `status-line` 0.4.2:
  the skills have clearer descriptions, examples, requirements, limitations, and troubleshooting.
- `/notify:test` explains phone, network, and service errors too.
- `duet` 0.1.1: the argument hint of `/duet:team` is shorter, so that skill checkers no longer
  mistake it for an XML tag.
- Every skill starts with a title heading.

### Fixed

- `status-line` 0.4.4:
  - A failed update keeps the installed HUD, and setup falls back to Python when `uv` fails.
  - On Windows, the HUD is no longer blank when the terminal width is unknown.
  - On Windows, setup notices when the installation failed, and checks the command before saving it.
  - Without an installation, the HUD runs the newest version in the plugin cache, also after 0.9.
  - A config file with a byte order mark works, and one that isn't UTF-8 no longer blanks the HUD.
  - `/status-line:configure` refuses unknown colors and color roles.
  - The `minimal` preset no longer keeps git hidden after you add it to `segments`.
  - The branch shows before the first commit.
- `notify` 0.2.4: prompts and agent reports during a task no longer restart its clock, which could
  suppress the alert at the end. On macOS, the first alert's help is shown even if an earlier try failed.
- `kickoff` 0.1.2: the final check lists `.env.development` and `.env.test` under "Look at", not as
  secrets to fix.
- `status-line` 0.4.3: the examples of `/status-line:configure` keep the user's other segments, and
  hide git without changing the list.

## 2027-01-01

Everything released since 0.1.0, up to this date.

### Removed

- `agent-router` plugin and its status-line `router` segment integration.

### Added

- `kickoff` 0.1.0: `/kickoff:new` sets up a new project in fixed steps, from requirements, stack, and
  a plan you agree to, to structure, dependencies, configuration, and a final check.
- `duet` 0.1.0: Claude and OpenAI Codex work as a team. Each does what the other can't,
  such as images, and they help and review each other.
- `recall` 0.1.0: `/recall:find` answers from your past Claude Code sessions and gives the
  command to resume them.
- `standup` 0.2.0: updates are written in short, casual lines under Done, In Progress, and
  Blocked. The report names uncommitted files, and includes projects with recent unfinished
  work but no commits or sessions. It also has every prompt of every session, not just some.
- `standup` 0.1.0: `/standup:standup` writes a daily standup or weekly summary from your
  commits and Claude Code sessions.
- `notify` 0.2.0: Microsoft Teams alerts, and `/notify:setup` to set up each channel. It
  finds the Telegram chat ID by itself.
- `notify` 0.1.2: on macOS, the first alert explains how to allow notifications and
  opens the right settings page.
- `notify` 0.1.1: macOS notifications show the plugin's own name and icon.
- `notify` 0.1.0: desktop, sound, Slack, phone, and Telegram alerts when Claude
  finishes, needs your permission, or stops on an error.
- `status-line` 0.4.0: `tools`, `agents`, and `todos` segments show live activity from
  the session transcript, and `usage.showPace` projects usage to the reset. Both are
  part of the `full` preset.
- `status-line` 0.3.0: `rowGap` adds blank rows between HUD rows, and
  `bottomGap` adds them below the HUD.
- `status-line` 0.2.0: `effort`, `cache`, `pr`, `agent`, `worktree`, `vim`, and
  `name` segments, the gateway `spend` usage window, and `context.percentOf`.
- `status-line` `newline` entry in `segments` to split the HUD into rows; the
  `full` preset now uses two.
- Open-source project documentation, contribution guidance, community standards,
  templates, and development quality checks.

### Changed

- `status-line` 0.4.1, `notify` 0.2.2, `standup` 0.2.1, `recall` 0.1.1: commands are now skills.
  You use them as before.
- `status-line` 0.4.1: setup and configuration can only run the plugin's own script without asking,
  and Claude no longer starts setup by itself. Unknown options and values are refused.
- `status-line` setup sets `refreshInterval` to 60 seconds when none is set.

### Fixed

- `status-line` 0.4.1: setup could replace the status line with an empty command. It now runs the
  command once before it changes `settings.json`.
- `status-line` 0.4.1: setup and configuration find the plugin's folder by themselves.
- `notify` 0.2.1: closes the connection when a server answers with an error, and reports the HTTP
  status when a redirect has a malformed address.
- `status-line` keeps 4 columns free (`widthMargin`) so Claude Code no longer cuts
  the line off, and counts emoji and CJK characters as two columns.
- `status-line` no longer goes blank when Python defaults to a legacy Windows code
  page, and its git checks no longer take optional locks.
- `status-line` shows the auto-compact limit next to the percentage measured against
  it (`184k/400k 46%`), instead of the full context window.
- `status-line` no longer assumes a 200k context window when Claude Code reports no
  size; it shows the token count alone.
- `status-line` setup keeps existing `statusLine` options such as `padding`.
- `status-line` Windows command runs in both Git Bash and PowerShell when its path
  needs no quoting.

## [0.1.0] - 2026-05-31

### Added

- Initial `status-line` Claude Code plugin with model, project, git, context,
  usage, cost, and session segments.
- Cross-platform setup scripts for Unix-like shells and PowerShell.
- Standard-library Python implementation with unit tests.
