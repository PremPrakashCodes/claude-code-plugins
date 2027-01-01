---
name: setup
description: Install the status-line HUD and set it as the Claude Code statusLine. Use when setting it up for the first time, after a plugin update, or when the status line is blank.
disable-model-invocation: true
allowed-tools: AskUserQuestion, Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh":*)
metadata: {author: Prem Prakash Sharma, tags: [status-line, installation]}
---

# Set Up the Status Line

## Purpose

Set up the status-line HUD for the user: install it, connect it to Claude Code, and show that it
works.

## Requirements

Python 3.8 or newer, or `uv`. If there is neither, ask the user to install one of them from
https://www.python.org/downloads/ or https://docs.astral.sh/uv/, and to run `/status-line:setup`
again.

Run each command below by itself, exactly as written, without `cd`, variables, or pipes, so that
it needs no extra permission. Each one stands alone. If one fails, tell the user what it printed,
and stop: don't edit `settings.json` by hand to get around it.

## 1. Look at what is there

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" status
```

It prints where the config and settings are, and what is connected now:

```text
config: /path/to/status-line/config.json (not created yet)
settings: /path/to/settings.json
current statusLine command: none
```

"(not created yet)" means that there is no config, which matters in step 4.

If another status line is set (its command does not mention `status-line`), ask with
AskUserQuestion whether to replace it. If not, stop.

## 2. Install

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" install
```

This uses `uv` if it is there, otherwise Python's own `venv`, otherwise the system's Python without
installing anything. All three work; mention it only if it fell back to the last one. It can take
a minute.

## 3. Connect

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" wire
```

Only if the user agreed to replace another status line, run this instead:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" wire --replace
```

It runs the HUD once as a
check, backs up `settings.json`, and then changes only `statusLine`, keeping options such as
`padding`. The old command is saved next to the HUD's config.

## 4. Choose a preset

Skip this if step 1 showed the config without "(not created yet)". Setup is often run again after an update,
and must not touch settings the user has made.

Otherwise ask with AskUserQuestion:

- **essential** (recommended): model, project, git, context, usage
- **minimal**: model and context percentage
- **full**: two rows plus live activity; adds effort, pull request, cache, cost, session, and more

Put their choice in place of `essential`, such as `preset full --if-missing`:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" preset essential --if-missing
```

## 5. Finish

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" preview
```

Show the preview. With the essential preset it looks like this, in color:

```text
[Opus 5.5] | my-project | ctx ▰▱▱▱▱▱▱▱▱▱ 86k/1.0M 9% | 5h: 6% (2h 16m) | 7d: 44% (3d 5h)
```

Then tell the user:

- The HUD appears right away, without a restart.
- `/status-line:configure` changes how it looks.
- After a plugin update, they should run `/status-line:setup` again to refresh the installed copy.
  Their settings are kept.

If `padding` is set under `statusLine` in the settings file from step 1, the HUD needs more free space: offer to run `hud.sh set
widthMargin=N` in the same way, where N is 4 plus twice the padding.

## Limitations

Claude Code runs one status line at a time, so the HUD replaces another one. The installed copy
doesn't update itself with the plugin.

## Troubleshooting

- **The HUD stays blank:** the user should check that they accepted the workspace trust dialog, and
  that neither `disableAllHooks` nor a managed `allowManagedHooksOnly` is set.
- **"Another status line is set":** nothing changed. Ask before using `--replace`, as in step 1.
- **"is not valid JSON, so it was left alone":** show the user which file, and let them fix it.

## Windows without Git Bash

`hud.sh` needs Bash. In PowerShell, install with
`& "${CLAUDE_PLUGIN_ROOT}/scripts/install.ps1"`, and run the other steps with
`python "${CLAUDE_PLUGIN_ROOT}/src/manage.py"` in place of `hud.sh`.
