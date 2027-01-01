---
name: setup
description: Install the status-line HUD and set it as your Claude Code statusLine
disable-model-invocation: true
allowed-tools: AskUserQuestion, Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh":*)
---

# Set Up the Status Line

Set up the status-line HUD for the user: install it, connect it to Claude Code, and show that it
works.

Run each command below by itself, exactly as written, without `cd`, variables, or pipes, so that
it needs no extra permission. Each one stands alone. If one fails, tell the user what it printed,
and stop: don't edit `settings.json` by hand to get around it.

## 1. Look at what is there

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" status
```

If another status line is set (its command does not mention `status-line`), ask with
AskUserQuestion whether to replace it. If not, stop.

## 2. Install

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" install
```

This uses `uv` if it is there, otherwise Python's own `venv`, otherwise the system's Python without
installing anything. All three work; mention it only if it fell back to the last one. It can take
a minute.

If there is neither Python 3.8+ nor `uv`, ask the user to install one of them from
https://www.python.org/downloads/ or https://docs.astral.sh/uv/, and to run `/status-line:setup`
again.

## 3. Connect

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" wire
```

Add `--replace` only if the user agreed to replace another status line. It runs the HUD once as a
check, backs up `settings.json`, and then changes only `statusLine`, keeping options such as
`padding`. The old command is saved next to the HUD's config.

## 4. Choose a preset

Skip this if step 1 showed a config that already exists. Setup is often run again after an update,
and must not touch settings the user has made.

Otherwise ask with AskUserQuestion:

- **essential** (recommended): model, project, git, context, usage
- **minimal**: model and context percentage
- **full**: two rows plus live activity; adds effort, pull request, cache, cost, session, and more

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" preset essential --if-missing
```

## 5. Finish

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" preview
```

Show the preview, and tell the user:

- The HUD appears right away, without a restart. If it stays blank, they should check that they
  accepted the workspace trust dialog, and that neither `disableAllHooks` nor a managed
  `allowManagedHooksOnly` is set.
- `/status-line:configure` changes how it looks.
- After a plugin update, they should run `/status-line:setup` again to refresh the installed copy.
  Their settings are kept.

If `padding` is set under `statusLine`, the HUD needs more free space: offer to run `hud.sh set
widthMargin=N` in the same way, where N is 4 plus twice the padding.

## Windows without Git Bash

`hud.sh` needs Bash. In PowerShell, install with
`& "${CLAUDE_PLUGIN_ROOT}/scripts/install.ps1"`, and run the other steps with
`python "${CLAUDE_PLUGIN_ROOT}/src/manage.py"` in place of `hud.sh`.
