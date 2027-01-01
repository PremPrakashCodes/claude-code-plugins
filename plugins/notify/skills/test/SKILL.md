---
name: test
description: Send a test alert to every channel that is turned on
disable-model-invocation: true
---

# Test the Alerts

The plugin's hook has just sent a test alert and added a "notify test results" list to
your context. Report that list to the user, one line per channel. Don't run any
commands.

- If a channel failed, explain the likely cause from its error, and suggest
  `/notify:setup` with that channel's name to fix it.
- If Slack, Teams, Telegram, and phone are all off, mention that `/notify:setup` adds them.
- "sent" means handed over without an error; macOS does not report whether it was shown.
  If desktop was sent on macOS, always end with this: "Don't see it? Open System
  Settings > Notifications > Claude Code Notify, turn on Allow notifications, pick a
  visible alert style, and check that Focus is off. Then run /notify:test again."
- Telegram errors: HTTP 401 means a wrong bot token. HTTP 400 usually means a wrong chat
  ID. HTTP 403 means the user has not pressed Start in the bot's chat, or blocked it.
- Slack or Teams errors: HTTP 400, 401, 403, 404 or 410 usually mean the webhook URL is
  incomplete, or was deleted or turned off.
- If there is no results list, the hook did not run: Python 3.8 or newer is probably
  missing from PATH, or hooks are disabled.

Never ask the user to paste a webhook URL, topic, or token into the chat.
