# status-line

A configurable status-line HUD for [Claude Code](https://claude.com/claude-code):
model, project, git, a context-usage bar, and rate-limit windows - rendered on one
line (or expanded to several).

```
[Opus 5.5] | claude | git:(main*) | ctx ▰▱▱▱▱▱▱▱▱▱ 86k/1.0M | 5h: 6% (2h 17m) | 7d: 44% (3d 6h)
```

### Previews

#### Flat Terminal Status Line HUD

![Flat Terminal Screenshot](assets/status-line-preview.png)

## Install

From within Claude Code:

```text
/plugin install status-line --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
/status-line:setup
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

`setup` picks the best available Python runtime (uv → `python -m venv` + pip →
system Python), wires the `statusLine` command into your `settings.json` (backing
up the existing one first), seeds a starter config, and shows a preview. Run
`/reload-plugins` after installing so Claude Code exposes `/status-line:setup`.
Claude Code picks up the new status line automatically. Setup also sets
`refreshInterval` to 60 seconds, unless you already have one, so reset countdowns
stay current while the session is idle.

Requires Python 3.8+ **or** [uv](https://docs.astral.sh/uv/) on your PATH.

## Features

- Model and project context at a glance.
- Git branch, dirty state, ahead/behind counts, and optional file stats.
- Context window usage with selectable progress-bar styles.
- 5-hour and 7-day rate-limit windows with reset countdowns.
- Spend-limit usage behind a Claude apps gateway.
- Optional live activity: running tools, subagents, and todo progress.
- Optional usage pace: where each rate-limit window is heading by its reset.
- Optional cost, duration, and line-change session details.
- Optional effort, prompt-cache, pull request, agent, worktree, vim, and session
  name segments.
- Compact one-line layout or expanded multi-line layout.
- Themes, custom colors, custom labels, and partial config overrides.
- Fail-silent runtime behavior so prompt rendering is never interrupted by a
  traceback.

## Configure

```text
/status-line:configure
```

Or edit the config file directly - it is **deep-merged over the built-in
defaults**, so you only set the keys you want to change:

```
$CLAUDE_CONFIG_DIR/plugins/status-line/config.json   (~/.claude/... by default)
```

The authoritative list of options, themes, and presets lives in
[`src/hud/config.py`](src/hud/config.py) (`DEFAULTS`, `THEMES`, `PRESETS`).

### Options Reference

Top-level options:

| Key               | Values / type                                   | What it controls                                                                                                                                                                                                           |
| ----------------- | ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `layout`          | `compact`, `expanded`                           | One line (or rows split by `newline`), or one segment per line.                                                                                                                                                            |
| `rowGap`          | 0 to 3                                          | Blank rows between rows split by `newline`. Default: 0.                                                                                                                                                                    |
| `bottomGap`       | 0 to 3                                          | Blank rows below the HUD, above Claude Code's own footer. Default: 0.                                                                                                                                                      |
| `separator`       | string                                          | Text between compact segments. Default: space, pipe, space.                                                                                                                                                                |
| `theme`           | `default`, `nord`, `dracula`, `gruvbox`, `mono` | Base color theme.                                                                                                                                                                                                          |
| `pathLevels`      | number                                          | Directory levels shown in the project segment.                                                                                                                                                                             |
| `segments`        | array                                           | Segment order. Known segments: `model`, `project`, `git`, `context`, `usage`, `cost`, `session`, `effort`, `cache`, `pr`, `agent`, `worktree`, `vim`, `name`, `tools`, `agents`, `todos`. Omit a segment to hide it; add `newline` to start a new row. |
| `widthMargin`     | number                                          | Columns kept free at the end of the line. Default: 4, the spacing Claude Code adds. If you set `statusLine.padding`, add twice its value.                                                                                  |
| `colors`          | object                                          | Per-role color overrides applied on top of the active theme.                                                                                                                                                               |
| `customBarFilled` | string or `null`                                | Overrides the filled glyph for standard bar styles.                                                                                                                                                                        |
| `customBarEmpty`  | string or `null`                                | Overrides the empty glyph for standard bar styles.                                                                                                                                                                         |

Model options:

| Key              | Values / type   | What it controls                                                                                 |
| ---------------- | --------------- | ------------------------------------------------------------------------------------------------ |
| `model.format`   | `short`, `full` | `short` trims the leading `Claude ` and parenthetical details; `full` uses the raw display name. |
| `model.brackets` | boolean         | Wraps the model name in brackets, for example `[Opus 5.5]`.                                      |

Context options:

| Key                     | Values / type                       | What it controls                                                                          |
| ----------------------- | ----------------------------------- | ----------------------------------------------------------------------------------------- |
| `context.label`         | string                              | Label before the context usage, default `ctx`.                                            |
| `context.value`         | `tokens`, `percent`, `both`, `none` | Shows token count, percent, both, or hides the value.                                     |
| `context.percentOf`     | `autocompact`, `window`             | Base for the bar, percent, and token limit: the auto-compact point, or the full window.   |
| `context.bar`           | boolean                             | Shows or hides the context progress bar.                                                  |
| `context.barStyle`      | bar style                           | Progress-bar style. See [Bar Styles](#bar-styles).                                        |
| `context.barWidth`      | number                              | Width of the context progress bar.                                                        |
| `context.warnThreshold` | number                              | Percent where context color changes to warning.                                           |
| `context.critThreshold` | number                              | Percent where context color changes to critical.                                          |

Usage-window options:

| Key                     | Values / type          | What it controls                                                   |
| ----------------------- | ---------------------- | ------------------------------------------------------------------ |
| `usage.windows`         | array                  | Windows to show. Supported windows: `5h`, `7d`, `spend`.           |
| `usage.labels`          | object                 | Renames usage windows, for example `{ "7d": "weekly" }`.           |
| `usage.value`           | `percent`, `remaining` | Shows used percent or remaining percent.                           |
| `usage.showSpendAmount` | boolean                | Adds dollars to the `spend` window, for example `$314.12/$500.00`. |
| `usage.bar`             | boolean                | Shows or hides usage progress bars.                                |
| `usage.barStyle`        | bar style              | Progress-bar style. See [Bar Styles](#bar-styles).                 |
| `usage.barWidth`        | number                 | Width of usage progress bars.                                      |
| `usage.showReset`       | boolean                | Shows or hides the reset countdown.                                |
| `usage.resetFormat`     | `relative`, `absolute` | Reset time display, for example `2h 17m` or `14:30`.               |
| `usage.showPace`        | boolean                | Adds where usage is heading, for example `→130%`. Off by default.  |
| `usage.warnThreshold`   | number                 | Percent where usage color changes to warning.                      |
| `usage.critThreshold`   | number                 | Percent where usage color changes to critical.                     |

Git options:

| Key                   | Values / type      | What it controls                                        |
| --------------------- | ------------------ | ------------------------------------------------------- |
| `git.show`            | boolean            | Enables or disables the git segment.                    |
| `git.showDirty`       | boolean            | Adds `*` when the worktree is dirty.                    |
| `git.showAheadBehind` | boolean            | Shows ahead/behind counts.                              |
| `git.showFileStats`   | boolean            | Shows modified, added, deleted, and untracked counts.   |
| `git.wrap`            | `[prefix, suffix]` | Text around the branch name. Default: `["git:(", ")"]`. |

With `usage.showPace`, `5h: 60% →120%` means that at the window's average rate so far,
usage would reach 120% of the limit before the reset. It appears only from a projected
90%, once at least 10% is used, and only for the `5h` and `7d` windows.

Cost and session options:

| Key                    | Values / type | What it controls                                |
| ---------------------- | ------------- | ----------------------------------------------- |
| `cost.label`           | string        | Prefix for the cost segment. Default: `$`.      |
| `session.showDuration` | boolean       | Shows session duration when available.          |
| `session.showLines`    | boolean       | Shows added/removed line counts when available. |

Other segments, all off by default and hidden when Claude Code sends no data:

| Segment    | Shows                                                                               | Options                   |
| ---------- | ----------------------------------------------------------------------------------- | ------------------------- |
| `effort`   | Reasoning effort level, plus `fast` in fast mode.                                   | none                      |
| `cache`    | Prompt-cache hit ratio, marked `cold` once the cache expires. Claude Code 2.1.251+. | `cache.label`             |
| `pr`       | Open pull request, or GitLab merge request, and its review state.                   | `pr.showState`, `pr.link` |
| `agent`    | Agent name when running with `--agent`.                                             | none                      |
| `worktree` | Worktree name.                                                                      | none                      |
| `vim`      | Vim mode. Set `statusLine.hideVimModeIndicator` to avoid showing it twice.          | none                      |
| `name`     | Session name.                                                                       | none                      |

Claude Code 2.1.336+ reports context usage against the auto-compact window, not the
model's full window. The HUD shows the matching token limit, such as `184k/400k 46%`.
Claude Code does not send that limit, so it is worked out from the tokens used and the
percentage; below 5% the full window is shown instead. Set `context.percentOf` to
`window` to measure against the full window, such as `184k/1.0M 18%`.

### Live Activity

Three segments, off by default, show what Claude is doing. They work best on their own
row, which disappears when there is nothing to show:

```text
▸ Fix token refresh (1/3) | ◐ Explore: Find auth code (2m 15s) | ◐ Edit: auth.py | ✓ Read ×3
```

```json
{
  "segments": ["model", "project", "git", "context", "usage", "newline", "todos", "agents", "tools"]
}
```

| Segment  | Shows                                                                       | Options                                          |
| -------- | --------------------------------------------------------------------------- | ------------------------------------------------ |
| `todos`  | The current todo and how many are done.                                     | `todos.maxWidth`                                 |
| `agents` | Running subagents with elapsed time, and those finished in the last minute. | `agents.max`, `agents.showDescription`           |
| `tools`  | Running tools, and how often each finished in the current turn.             | `tools.showTarget`, `tools.maxDone`, `tools.hide` |

- Claude Code refreshes the line on events and every `statusLine.refreshInterval` seconds.
  Lower that in `settings.json`, for example to 5, to keep running tools and times current.
- `tools.showTarget` shows the start of Bash commands. Turn it off when sharing your screen.
- These segments read the local session transcript. Its format is not documented, so a
  Claude Code update may hide them until this plugin is updated.

### Bar Styles

Use these values for `context.barStyle` or `usage.barStyle`:

| Style     | Filled / empty                 |
| --------- | ------------------------------ |
| `rounded` | `▰` / `▱`                      |
| `blocks`  | `█` / `░`                      |
| `shade`   | `█` / `▒`                      |
| `bars`    | `▮` / `▯`                      |
| `dots`    | `●` / `○`                      |
| `line`    | `━` / `─`                      |
| `equals`  | `=` / `-`, wrapped in brackets |
| `hash`    | `#` / `.`, wrapped in brackets |
| `ascii`   | `#` / `-`, wrapped in brackets |
| `arrows`  | `►` / `─`                      |
| `smooth`  | fractional block bar           |
| `braille` | braille block bar              |

Run `status-line --styles` to preview them in your terminal.

### Themes And Colors

Built-in themes:

```text
default, nord, dracula, gruvbox, mono
```

Set `"theme"` for the base palette, then override individual roles under
`"colors"`. Color specs can be named colors (`green`, `brightMagenta`, `gray`),
256-color indexes (`208`), hex colors (`#ff8800`), or `+`-joined styles such as
`yellow+underline`.

Color roles:

```text
model, project, gitLabel, gitBranch, label, separator, value, valueDim,
barEmpty, contextOk, contextWarn, contextCrit, cost, session, linesAdded,
linesRemoved, 5h, 7d, spend, info, usageWarn, usageCrit
```

Text styles:

```text
bold, dim, faint, italic, underline, blink, reverse, strike
```

### Presets

| Preset      | What it enables                                                                                                                            |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `minimal`   | `model` + `context`, with context shown as percent.                                                                                        |
| `essential` | Default set: `model`, `project`, `git`, `context`, `usage`.                                                                                |
| `full`      | Two rows, plus a live activity row. Adds usage pace, `effort`, `pr`, `cache`, `cost`, `session`, `agent`, `worktree`, context `both`, git file stats, duration, and line counts. |

### Example Config

User config is partial. This is enough to switch theme, show context percent,
and relabel the weekly usage window:

```json
{
  "theme": "nord",
  "context": {
    "value": "both",
    "barStyle": "smooth"
  },
  "usage": {
    "labels": {
      "7d": "weekly"
    }
  }
}
```

## Preview

Run the non-installed previews from the `plugins/status-line` directory:

```bash
# installed console script
status-line --demo
# or, no install, any Python 3.8+
python3 src/statusline.py --demo
# preview a specific config file
status-line --demo --config /path/to/config.json
# list bar styles
status-line --styles
```

The HUD reads Claude Code's status-line JSON payload on stdin; `--demo` renders
sample data instead. It is fail-silent by design - any error prints a blank line
rather than crashing your prompt.

## Develop

Create a local environment:

```bash
cd plugins/status-line
python3 -m venv .venv
source .venv/bin/activate
# Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Run tests and quality checks:

```bash
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
```

The runtime package is intentionally small:

| Module           | Responsibility                                         |
| ---------------- | ------------------------------------------------------ |
| `skills/`        | What Claude does for setup and configuration           |
| `scripts/hud.sh` | Runs one setup or configuration step                   |
| `hud/manage.py`  | Those steps: checks options, writes the settings       |
| `hud/cli.py`     | CLI entry point, demo payload, stdin handling          |
| `hud/data.py`    | Tolerant parsing of Claude Code status-line JSON       |
| `hud/config.py`  | Defaults, themes, presets, config loading              |
| `hud/render.py`  | Segment composition, truncation, per-segment isolation |
| `hud/colors.py`  | ANSI color parsing, control-character stripping        |
| `hud/bars.py`    | Progress bar styles                                    |
| `hud/gitinfo.py` | Best-effort git status probing                         |
| `hud/transcript.py` | Tools, agents, and todos from the session transcript |

See the repository [architecture guide](../../docs/ARCHITECTURE.md) for broader
maintainer guidance.

## Privacy

The HUD runs on your computer and sends nothing. It reads the data Claude Code gives its status
line, the git status of the current folder, and, for the live activity segments only, the session
transcript. What it shows can include file names and the start of commands, so check your screen
before you share it.

Setup changes only `statusLine` in `settings.json`, and makes a backup first.

## Troubleshooting

- Run `python3 src/statusline.py --demo` to check whether the renderer works
  outside Claude Code.
- Run `python3 src/statusline.py --styles` to confirm the installed runtime is
  the expected version.
- Run `/reload-plugins` after plugin updates so Claude Code sees the latest
  skills, then re-run `/status-line:setup` to refresh the stable runtime under
  `$CLAUDE_CONFIG_DIR/plugins/status-line/.venv`.
- If the status line never appears, accept the workspace trust dialog, and check
  that `disableAllHooks` (or a managed `allowManagedHooksOnly`) is not set.
- If output is blank, temporarily preview with `--demo --config /path/to/config`
  and check whether the config file is valid JSON.

## License

MIT. See [LICENSE](LICENSE).
