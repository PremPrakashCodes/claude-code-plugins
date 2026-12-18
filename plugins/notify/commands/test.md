---
description: Send a test alert to every channel that is turned on
disable-model-invocation: true
---

The plugin's hook has just sent a test alert and added a "notify test results" list to
your context. Report that list to the user, one line per channel. Don't run any
commands.

- If a channel failed, explain the likely cause from its error. Settings are changed in
  `/config`, or in `/plugin` under notify for the Slack and ntfy values and the Telegram token.
- "sent" means handed over without an error. If the user saw no desktop notification on
  macOS, they should allow notifications for Claude Code Notify in System Settings >
  Notifications, check that Focus is off, and run this test again.
- Telegram errors: HTTP 401 means a wrong bot token. HTTP 400 usually means a wrong chat
  ID. HTTP 403 means the user has not pressed Start in the bot's chat, or blocked it.
- If there is no results list, the hook did not run: Python 3.8 or newer is probably
  missing from PATH, or hooks are disabled.

Never ask the user to paste a webhook URL, topic, or token into the chat.
