---
name: test
description: Send a test alert to every channel that is turned on, and explain any that fail. Use when alerts were just set up or changed, or don't arrive.
disable-model-invocation: true
metadata: {author: Prem Prakash Sharma, tags: [notifications, alerts, testing]}
---

# Test the Alerts

## Purpose

The plugin's hook has just sent a test alert and added a "notify test results" list to
your context. Report that list to the user, one line per channel. Don't run any
commands.

## Report

Each channel is "sent", "off", or "failed"
with the error. For example, this list:

```text
notify test results:
- desktop: sent
- sound: off
- slack: sent
- teams: off
- telegram: failed, the server answered HTTP 401
- phone: off
```

becomes:

```text
- Desktop: sent
- Sound: off
- Slack: sent
- Teams: off
- Telegram: failed, the bot token is wrong. Run /notify:setup telegram to enter it again
- Phone: off
```

More examples:

| The list | Your report |
| --- | --- |
| Desktop and Slack sent, the rest off | "Alerts work: sent to desktop and Slack." |
| Everything off | "No alerts are turned on. Run /notify:setup to add one." |
| Slack failed with HTTP 404, phone could not reach the server | One line for each, the webhook to replace first, then the network to check |
| No list at all | "The test did not run", with the likely cause from Requirements |

## Troubleshooting

- If a channel failed, explain the likely cause from its error, and suggest
  `/notify:setup` with that channel's name to fix it.
- If Slack, Teams, Telegram, and phone are all off, mention that `/notify:setup` adds them.
- If desktop was sent on macOS, always end with this: "Don't see it? Open System
  Settings > Notifications > Claude Code Notify, turn on Allow notifications, pick a
  visible alert style, and check that Focus is off. Then run /notify:test again."
- Telegram errors: HTTP 401 means a wrong bot token. HTTP 400 usually means a wrong chat
  ID. HTTP 403 means the user has not pressed Start in the bot's chat, or blocked it.
- Slack or Teams errors: HTTP 400, 401, 403, 404 or 410 usually mean the webhook URL is
  incomplete, or was deleted or turned off.
- Phone errors: HTTP 401 or 403 means the topic is protected, and `ntfy_token` is missing or
  wrong. HTTP 429 means too many alerts in a short time; wait and test again.
- "could not reach the server": a network, proxy, or firewall problem, or a mistyped address.
  HTTP 500 or higher is a problem at the service; try again later.
- "is not installed", "timed out", or "failed" after a program's name: desktop or sound needs that
  program on this computer.
- Any other error: quote it, and say that you don't know the cause rather than guess.

## Requirements

The hook needs Python 3.8 or newer. If there is no results list, it did not run: Python is
probably missing from PATH, or hooks are disabled.

## Limitations

"sent" means handed over without an error. macOS does not report whether an alert was shown, and
a service can accept one without delivering it.

Never ask the user to paste a webhook URL, topic, or token into the chat.
