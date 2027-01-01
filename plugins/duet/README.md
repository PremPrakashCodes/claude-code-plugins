# duet

[Claude Code](https://claude.com/claude-code) and
[OpenAI Codex](https://developers.openai.com/codex/cli) working as a team. Each does what the other
can't, they ask each other for what they need, and they check each other's work. You talk to
Claude, which puts the parts together.

```text
> Make a landing page for our mug shop with a hero photo and a live price calculator

Codex is making the photo, which I can't. I'm writing the page in the meantime.
...
The page is ready in index.html. Codex made the photo, and I built the page and calculator.
```

## Install

From within Claude Code:

```text
/plugin install duet --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

Requires Python 3.8+ and the [Codex CLI](https://developers.openai.com/codex/cli) on your PATH.
Log in to Codex once with `codex login`.

## Use

Just work as usual. Claude brings in Codex when there is a gap to fill, or ask for it: "work with
Codex on the payment retries", or directly:

```text
/duet:team find out why the login test fails now and then
```

To stop Claude from using Codex in a project, say so in its `CLAUDE.md`.

## How They Work Together

| Gap                                                      | Filled by                           |
| -------------------------------------------------------- | ----------------------------------- |
| Claude can't make photos, illustrations, or textures     | Codex generates them                |
| Claude is stuck on a bug after two real attempts         | Codex looks at it fresh             |
| Claude lacks a tool or service that Codex has            | Codex uses it                       |
| Codex doesn't know your conversation or your wishes      | Claude passes on what matters       |
| Codex's sandbox blocks a command, or it can't see a page | Claude does it and sends the result |
| Either one can miss its own mistakes                     | The other one reviews the work      |

- **They split the work** and do independent parts at the same time.
- **They ask each other.** Codex ends with "Need from Claude" when something is missing. Claude
  gets it, within the permissions you gave, and Codex continues where it stopped.
- **They disagree openly.** Tests and evidence decide. If those don't, Claude chooses and tells you.
- **You get one result,** with what was checked, what is still open, and who did what.

A small part, such as an image, takes one Codex run. Working something out together takes several,
so it is slower and uses more of your Codex allowance.

## What Codex May Do

| Mode   | For                                  | Codex can                               |
| ------ | ------------------------------------ | --------------------------------------- |
| `ask`  | Opinions, diagnosis, reviews, images | Read files, but not change your project |
| `work` | Implementation                       | Also edit files in the current folder   |

Claude Code asks before Claude uses the skill by itself, and you can allow it for good in that
prompt. Claude picks the mode. Both follow your normal permission settings, so
Claude Code asks before anything is sent to Codex, unless you have allowed it. `work` needs a git repository, and Claude gets a list of
the files that changed, apart from git-ignored ones, so that it can review them. Generated
images are copied into your project as new files, never over existing ones.

The limits come from Codex's own sandbox, whatever your Codex configuration says. They cover the
commands Codex runs, **not MCP servers and apps you have connected to Codex**. Those follow their own
settings in Codex, also in `ask` mode, and may be able to change things.

## Privacy and Cost

The task Claude writes, attached images, and the files Codex reads are sent to OpenAI under your
Codex account, and each run counts toward its usage limits. Claude is told never to put
passwords, keys, or tokens in a task, but Codex can read files on your computer by itself.

## Troubleshooting

- **Not installed:** run `codex --version` in your terminal. If that works, restart Claude Code
  from that terminal so that it sees the same PATH.
- **Not logged in:** run `codex login`.
- **Model not supported:** Codex uses the model in `~/.codex/config.toml`. Change it there, or
  name another one in your request.
- **Look at a run again:** every result starts with a session ID. Open it with
  `codex resume <id>`.

## Develop

```bash
cd plugins/duet
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
claude --plugin-dir .   # try it in a session
```

The tests use a stand-in for Codex, so they need no account.

| Module                 | Responsibility                                         |
| ---------------------- | ------------------------------------------------------ |
| `skills/team/SKILL.md` | Tells Claude how to split, share, and check the work   |
| `duet/agreement.py`    | Tells Codex how the two work as a team                 |
| `duet/runner.py`       | Runs Codex and collects its answer, errors, and images |
| `duet/changes.py`      | Finds the files that changed during a run              |
| `duet/cli.py`          | Checks the input and prints the result                 |

## License

MIT. See [LICENSE](LICENSE).
