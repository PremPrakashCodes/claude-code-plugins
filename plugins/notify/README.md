# notify

Get an alert when [Claude Code](https://claude.com/claude-code) finishes a task or needs
your permission: on the desktop, as a sound, in Slack, Microsoft Teams, or Telegram, or on
your phone.

```text
Claude finished · shop          Claude needs you · shop
Worked for 4m 12s               Claude needs your permission to use Bash
```

## Install

From within Claude Code:

```text
/plugin install notify --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
/notify:test
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

Desktop and sound work right away. `/notify:test` sends a test alert to every channel
that is on and reports which ones worked.

To add Slack, Teams, Telegram, or your phone, run:

```text
/notify:setup
```

It walks you through one channel at a time, or straight to one with
`/notify:setup telegram`.

Requires Python 3.8+ on your PATH. On Windows, it also needs Git Bash.

On macOS, the first alert opens a small window. Choose **Open Settings**, turn on
**Allow notifications** for **Claude Code Notify**, and pick a visible alert style. Then
run `/notify:test` again. macOS hides the alerts until you do this once.

Claude Code warns that a hook reads every prompt you send. The plugin uses that event
only to note when a task began, so it can skip quick replies. It never saves or sends
your prompt.

## When It Alerts

| Alert                      | When                                                                                                              |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Claude finished            | A task that took 30 seconds or more ends. Not sent while subagents are still running, since Claude will continue. |
| Claude needs you           | A permission prompt or question has waited about six seconds without you typing.                                  |
| Claude stopped on an error | The turn ended on an API error, such as a rate limit.                                                             |

## Settings

The easiest way to change these is `/notify:setup`. Webhooks, tokens, and the ntfy URL are
secrets: they are kept in Claude Code's credential store, and you enter them in a masked
form, never in the chat. To open that form yourself:

```text
/plugin configure notify@PremPrakashCodes
```

Run `/reload-plugins` after a change.

| Setting            | Default | What it controls                                                                                         |
| ------------------ | ------- | -------------------------------------------------------------------------------------------------------- |
| `desktop`          | on      | Notification on this computer.                                                                           |
| `sound`            | on      | A different sound for finished, needs you, and error.                                                    |
| `slack_webhook`    | empty   | Slack incoming webhook URL.                                                                              |
| `teams_webhook`    | empty   | Microsoft Teams workflow webhook URL.                                                                    |
| `ntfy_url`         | empty   | ntfy topic URL for phone alerts.                                                                         |
| `ntfy_token`       | empty   | Access token, only for a protected ntfy topic.                                                           |
| `telegram_token`   | empty   | Telegram bot token.                                                                                      |
| `telegram_chat_id` | empty   | Chat the bot sends to.                                                                                   |
| `min_seconds`      | 30      | Shortest task that gets a "finished" alert. 0 alerts every time.                                         |
| `share_details`    | off     | Adds the start of Claude's message to Slack, Teams, Telegram, and phone alerts. See [Privacy](#privacy). |

### Slack

1. Create an app at <https://api.slack.com/apps>, turn on **Incoming Webhooks**, and add
   one to a channel or to a direct message with yourself.
2. Paste its URL, `https://hooks.slack.com/services/...`, into `slack_webhook`.

### Microsoft Teams

1. In Teams, open the **Workflows** app and pick the template that posts to a channel or
   chat when a webhook request is received.
2. Choose where to post, and put the URL it gives you in `teams_webhook`.

Your organization may have turned Workflows off. Then an administrator has to allow it.

### Phone

Phone alerts use [ntfy](https://ntfy.sh), a free, open-source app for Android and iPhone.

1. Install the ntfy app and subscribe to a topic with a long, random name.
2. Set `ntfy_url` to that topic, such as `https://ntfy.sh/a-long-random-name`.

Anyone who knows the name of a public ntfy topic can read it, so treat it like a
password. You can also use a protected topic with `ntfy_token`, or your own server.

### Telegram

1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot`, and put the
   token it gives you in `telegram_token`.
2. Open your new bot's chat, press **Start**, and send it any message.
3. Run `/reload-plugins`, then `/notify:setup telegram`. It finds your chat and saves its
   ID in `telegram_chat_id`.

Anyone with the token can control the bot, so keep it private. For a group, add the bot
to it; a group's ID is negative.

## Privacy

Desktop notifications show the first line of Claude's message. Alerts in Slack, Teams,
Telegram, and on your phone leave your computer, so by default they contain only the
project folder's name, what happened, and how long it took. Turn on `share_details` to
include that first line.

Nothing is sent anywhere until you set up one of those.

## Troubleshooting

- **No desktop notification on macOS:** allow notifications for **Claude Code Notify** in
  System Settings > Notifications, and check that Focus is off. The plugin builds this
  small app in its data folder, because macOS shows the icon of the app that sends a
  notification. If it can't be built, notifications come from **Script Editor** instead.
- **Linux:** desktop needs `notify-send` (libnotify). Sound needs `canberra-gtk-play` or
  `paplay`, and the freedesktop sound theme.
- **Over SSH or in a container:** desktop and sound would appear on the remote machine.
  Use one of the other channels there.
- **With `claude -p`:** Claude Code stops background hooks as it exits, so a "finished"
  alert may not be sent.
- Failed alerts never interrupt Claude. They are recorded, without secrets, in
  `notify.log` under `~/.claude/plugins/data/`, in the folder that starts with `notify`.

## Develop

```bash
cd plugins/notify
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
claude --plugin-dir .   # try it in a session
```

| Module                 | Responsibility                                             |
| ---------------------- | ---------------------------------------------------------- |
| `skills/`              | What Claude does for `/notify:setup` and `/notify:test`    |
| `hooks/hooks.json`     | Which Claude Code events run the plugin                    |
| `notifier/events.py`   | Decides whether an event deserves an alert                 |
| `notifier/channels.py` | Delivery to each channel                                   |
| `notifier/config.py`   | Reads the plugin's settings                                |
| `notifier/cli.py`      | Entry point, error log, `/notify:setup` and `/notify:test` |

## License

MIT. See [LICENSE](LICENSE).
