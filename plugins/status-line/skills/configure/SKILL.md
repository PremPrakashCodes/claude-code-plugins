---
name: configure
description: Configure the status-line HUD. Use when the user wants to change what their Claude Code status line shows or how it looks, such as adding the cost, hiding git, other colors, or a second row.
argument-hint: "[what to change]"
allowed-tools: AskUserQuestion, Bash(bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh":*)
metadata: {author: Prem Prakash Sharma, tags: [status-line, customization]}
---

# Configure the Status Line

## Purpose

Change the user's status-line HUD. They asked for: "$ARGUMENTS" (empty means use what they just
said, or ask).

## Requirements

The HUD, installed with `/status-line:setup`.

Run each command by itself, starting exactly as written, without `cd`, variables, or pipes, so that
it needs no extra permission.

## Steps

1. If the request is clear, go to step 2. Otherwise show the current HUD, and ask with
   AskUserQuestion about the one or two areas that fit what they want. Don't list every option.

   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" preview
   ```

2. To let them compare, preview options without saving them:

   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" preview theme=nord context.barStyle=blocks
   ```

3. Save only what they chose. Everything else in their config stays as it is:

   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/hud.sh" set context.barStyle=blocks usage.labels.7d=weekly segments=model,git,context
   ```

4. Show the preview again, and continue until they are happy. Changes show up at the next refresh
   of the status line.

`segments` replaces the whole list, so a segment that you leave out disappears. Before you set it, read
the current list: `status` prints the path of the config file, and `segments` is in there. If the file
or the option is missing, the default applies: `model,project,git,context,usage`. Then change only
what the user asked for, and keep the rest in its order. For example, if the current list is
`model,git,newline,context,usage,session`:

| The user asks | Command, after `hud.sh` |
| --- | --- |
| "Show the cost" | `set segments=model,git,newline,context,usage,session,cost` |
| "Put usage on its own row" | `set segments=model,git,newline,context,newline,usage,newline,session` |

These don't touch the list:

| The user asks | Command, after `hud.sh` |
| --- | --- |
| "Hide git" | `set git.show=false` |
| "Make the project name orange" | `set 'colors.project=#ff8800'` |
| "Show how much of my limit is left" | `set usage.value=remaining` |
| "Go back to the normal colors" | `unset theme` |

Other commands, used in the same way:

- `preset minimal`, `preset essential` or `preset full`: replaces the options that presets control,
  such as the segments, and keeps the rest, such as the theme and labels.
- `unset KEY`: back to the default.
- `statusline KEY=VALUE`: for `refreshInterval`, `padding`, and `hideVimModeIndicator`, which
  Claude Code reads from `settings.json`. It makes a backup first.

Put quotes around a value with spaces or special characters, such as `'colors.project=#ff8800'` or
`'separator= · '`.

## Limitations

It changes only the options below. It can't add new kinds of segments, and the preview uses sample
data, not the user's own numbers.

## Troubleshooting

- **A name or value is refused:** nothing was saved. The message lists the valid ones, so correct it
  and try again.
- **The config is not valid JSON:** show the user the error and let them decide. Don't overwrite it.
- **"No Python found", or the HUD was never installed:** point to `/status-line:setup`.
- **`git` is in `segments` but doesn't show:** older versions of the `minimal` preset also set
  `git.show=false`. Use `unset git.show`.
- **Any other error**, such as a file that can't be written: show what it printed and stop. Don't edit
  the config or `settings.json` by hand to get around it.
- **Saved, but the status line looks the same:** it changes at the next refresh, such as after the next
  message. Check that the segment is in `segments`. If the preview is right but the status line is
  not, suggest `/status-line:setup`, which refreshes the installed copy.

## Options

| To change | Options |
| --- | --- |
| What is shown, and the order | `segments`: `model`, `project`, `git`, `context`, `usage`, `cost`, `session`, `effort`, `cache`, `pr`, `agent`, `worktree`, `vim`, `name`, `tools`, `agents`, `todos`. `newline` starts a new row |
| Layout | `layout` (`compact`, or `expanded` with one segment per line), `separator`, `rowGap` and `bottomGap` (0 to 3), `pathLevels`, `widthMargin` |
| Bars | `context.barStyle`, `usage.barStyle`: `rounded`, `blocks`, `shade`, `bars`, `dots`, `line`, `equals`, `hash`, `ascii`, `arrows`, `smooth`, `braille`. Also `context.bar`, `usage.bar` (on or off), and `barWidth` for each |
| Context | `context.value` (`tokens`, `percent`, `both`, `none`), `context.label`, `context.percentOf` (`autocompact`, or `window` for the full window) |
| Usage limits | `usage.windows` (`5h`, `7d`, and `spend`, which needs a Claude apps gateway), `usage.labels.7d`, `usage.value` (`percent`, `remaining`), `usage.showReset`, `usage.resetFormat` (`relative`, `absolute`), `usage.showPace`, `usage.showSpendAmount` |
| Colors | `theme`: `default`, `nord`, `dracula`, `gruvbox`, `mono`. Single roles: `colors.project`, `colors.7d`, and so on, with a name, a number from 0 to 255, `#rrggbb`, or a style such as `yellow+underline` |
| When colors warn | `context.warnThreshold`, `context.critThreshold`, and the same under `usage` |
| Git | `git.show`, `git.showDirty`, `git.showAheadBehind`, `git.showFileStats` |
| Model, session, others | `model.format` (`short`, `full`), `model.brackets`, `session.showDuration`, `session.showLines`, `cost.label`, `cache.label`, `pr.showState`, `pr.link` |
| Live activity | `tools.showTarget`, `tools.maxDone`, `tools.hide`, `agents.max`, `agents.showDescription`, `todos.maxWidth` |

Options of a segment do nothing until the segment itself is in `segments`. Two segments go well with
a `statusline` option, so offer it when they are added:

- `tools`, `agents`, `todos`: best on their own row after `newline`, with `refreshInterval=5` to stay
  current.
- `vim`: `hideVimModeIndicator=true`, so that the mode is not shown twice.
