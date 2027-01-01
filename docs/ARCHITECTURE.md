# Architecture

This repository is a Claude Code plugin marketplace. The root exists to publish
and govern plugins; each plugin owns its runtime and contributor surface.

## Boundaries

```text
Marketplace root
|-- .claude-plugin/marketplace.json  # Lists available plugins
|-- .github/                         # Community and CI automation
|-- docs/                            # Shared maintainer documentation
`-- plugins/<plugin>/                # Self-contained plugin packages
```

Keep cross-plugin concerns at the root. Keep plugin-specific behavior, tests,
skills, setup scripts, and docs inside the plugin directory.

## status-line Runtime

The `status-line` plugin is a Python package with no runtime dependencies. It is
designed to run on every Claude Code status-line refresh, so startup cost and
failure handling matter.

Runtime flow:

1. Claude Code invokes the configured command and pipes a JSON payload to stdin.
2. `src/statusline.py` or the installed `status-line` console script delegates
   to `hud.cli:main`.
3. `hud.data.read_payload()` reads stdin and `hud.data.parse()` extracts a
   tolerant `HudData` model.
4. `hud.config.load()` deep-merges user config over defaults, then
   `hud.config.resolve_theme()` applies color overrides.
5. `hud.render.render()` calls segment renderers in configured order.
6. Each segment may fail independently; broken or unavailable segments are
   skipped.
7. Compact output is truncated by dropping trailing cells when terminal width is
   known.

`/status-line:setup` and `/status-line:configure` run `scripts/hud.sh`, one step per call:

1. `install` runs `install.sh` or `install.ps1`, which saves the command to run in `command.txt`.
   An earlier installation stays until the new one works.
2. `wire` runs that command once, then writes it to `settings.json`. It never writes a command that
   is missing or prints nothing.
3. All other steps are in `hud.manage`. It refuses unknown options and values, because the HUD
   itself ignores them silently.

Steps share files, not shell variables, since Claude runs each command in a fresh shell.

## notify Runtime

The `notify` plugin is a set of hooks with no install step. Every hook runs
`src/notify.py`, which reads the event from stdin:

1. `notifier.config.load()` reads the plugin options Claude Code exports.
2. `notifier.events.to_alert()` decides whether the event deserves an alert.
   `UserPromptSubmit` only records when the turn began, and `Interrupt` that it ended. Prompts in
   between, such as a background agent's report, don't restart the clock.
3. `notifier.channels.deliver()` sends to every enabled channel at once.

`/notify:setup` and `/notify:test` use a hook too, because only hooks receive the saved
secrets. It gives Claude the status of each channel, never a secret.

Hooks run in the background, except for those two commands, and always exit 0, so a failed
alert never disturbs the session. Errors are logged without URLs or tokens.

## standup Runtime

The `standup` plugin is one skill. `/standup:standup` has Claude run `src/standup.py`,
which prints a report that Claude turns into the update:

1. `digest.period.parse()` turns the requested period into a start and end time.
2. `digest.sessions.collect()` reads the prompts, title, and last reply of each session in
   the period from Claude Code's transcripts.
3. `digest.gitlog.collect()` reads the user's own commits in every known repository.
   Worktrees of one repository count as one project.
4. `digest.cli.render()` groups it by project, shortened to a fixed number of items.

The script only reads and never uses the network. A project that can't be read is skipped,
or named under "Notes" in the report.

## recall Runtime

The `recall` plugin is one skill, which Claude can also start by itself. `/recall:find`
has Claude choose search terms and run `src/recall.py`:

1. `history.transcripts.load()` splits every session into exchanges: a prompt and Claude's
   replies to it.
2. `history.search.search()` ranks them. Rare terms and terms in the question count more.
3. `history.cli` prints excerpts, and `--show` prints one exchange in full.

There is no index; each search reads the transcripts again. Matches in other projects are
only counted unless `--all` is given. `standup` has its own, similar transcript reader,
because plugins are installed separately and can't share code.

## duet Runtime

The `duet` plugin is one skill, `team`, which Claude starts when Codex can fill a gap. Claude
writes a message for Codex and pipes it to `src/codex.py`:

1. `duet.changes.snapshot()` records the modified files, in `work` mode only.
2. `duet.agreement` puts the working rules for Codex before the first task of a session.
   Follow-ups are sent as they are, because the session remembers them.
3. `duet.runner.run()` starts `codex exec` and reads its JSON events. The sandbox mode is
   always passed, so the user's Codex configuration can't widen it.
4. `duet.cli` prints the session ID, the answer, new images, and the changed files. After a
   failure too, because Codex may have done half of the work.

When to bring in Codex, how the two work together, and how to check the result are up to the
instructions in `SKILL.md`; the script makes no such decisions.

## kickoff Runtime

The `kickoff` plugin is one skill, `new`, which Claude can also start by itself. The workflow is in
`SKILL.md`, and the default stacks and layouts are in `references/stacks.md`. Claude runs
`src/kickoff.py` for three things, and it never changes the project:

1. `scaffold.look` describes the folder and the installed tools before Claude makes a plan.
2. `scaffold.fresh` copies what git would commit to a temporary folder, where Claude runs the
   project's own checks. This finds files that are needed but ignored.
3. `scaffold.check` looks for common mistakes in the finished project. It takes the file list from
   git too, so that it judges what would be committed. It exits with 1 if something must be fixed.

There are no project templates here. Official generators create the files, because templates would
soon be out of date.

## tidy Runtime

The `tidy` plugin is one skill, `storage`, which only the user can start. Claude runs `src/tidy.py`
twice, and the user chooses in between:

1. `scan` lists caches, build folders of idle projects, storage that other tools manage, and the Trash. It only
   reads, so the skill allows it without asking.
2. `clean` deletes the folders named. The skill doesn't allow it in advance, so Claude Code asks for
   permission as usual.

`storage.rules` alone decides what may be deleted, and both commands ask it. `clean` therefore
refuses any path that `scan` could not have listed, whatever Claude passes to it. When in doubt, such
as when git can't be asked, the answer is no. App caches are a fixed list, because some apps keep real
data in theirs, and are refused while the app runs. The user's keep list, in `storage.records`, comes before all rules, and
nothing runs if it can't be read.

## feature Workflow

The `feature` plugin has no runtime code. It is one skill, `build`, which only the user can start, and
three agents:

1. `explorer` and `architect` report to Claude before the user approves the design, `reviewer` after the
   feature is built. Claude itself writes all code, so that one context holds the whole change.
2. The agents have no editing tools, but they have `Bash`, for git and searching. That they only read
   is an instruction, not a guarantee.
3. The skill allows in advance only reading its own reference files, so edits and commands follow the
   user's permission settings.

The skill chooses the number of agents by the size of the feature. Their descriptions name
`/feature:build`, so that Claude doesn't start them for other work.

## Design Principles

- Runtime code uses only Python's standard library.
- User config is partial and deep-merged over defaults.
- Rendering is fail-silent: blank or degraded output is better than a prompt
  traceback.
- The session transcript is read only when a segment needs it, and only its last 16 MB.
- Git integration is best-effort and bounded by short subprocess timeouts.
- Tests should be deterministic, stripping ANSI codes and pinning time when
  needed.

## Extension Points

Add a new segment:

1. Extend `HudData` in `hud/data.py` only if the segment needs parsed payload
   state.
2. Add a `_seg_<name>` renderer in `hud/render.py`.
3. Register it in `_RENDERERS`.
4. Add default config in `hud/config.py`.
5. Add render tests for enabled, disabled, missing-data, and failure cases.
6. Document the segment in `plugins/status-line/README.md`.

Add a new config option:

1. Add a conservative default to `DEFAULTS`.
2. Read it with `.get()` or rely on the deep-merged default when appropriate.
3. Add tests for partial user config so backwards compatibility stays clear.
4. Update README tables and the `configure` skill if the option is user-facing.

Add a new plugin:

1. Create `plugins/<name>/` with `.claude-plugin/plugin.json`.
2. Keep plugin implementation and tests inside that directory.
3. Register the plugin in `.claude-plugin/marketplace.json`.
4. Add root README and changelog entries.

## Release Flow

1. Land changes through a pull request.
2. Keep `[Unreleased]` in `CHANGELOG.md` current.
3. Bump plugin versions for behavior changes.
4. Run `make check`.
5. Merge to `main`.
6. Verify installation from Claude Code.
