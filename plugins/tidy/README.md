# tidy

Free disk space from [Claude Code](https://claude.com/claude-code). It finds caches, unused
Docker data, the Trash, and build files that can be made again, such as `node_modules` in projects you
haven't touched for months, and deletes what you pick.

```text
> /tidy:storage

31.7 GB free of 245 GB. I found 8.5 GB that can be made again:

- Old projects, 6.3 GB: mostly node_modules in aurora (126 days) and portfolio (115 days)
- Caches, 2.2 GB: npm, Cargo, and Playwright browsers

Which should I delete?
```

## Install

From within Claude Code:

```text
/plugin install tidy --marketplace PremPrakashCodes/claude-code-plugins
/reload-plugins
```

Before Claude Code 2.1.275, run `/plugin marketplace add PremPrakashCodes/claude-code-plugins` first,
and install without `--marketplace`.

Requires Python 3.8+ on your PATH. `git` is needed to clean projects that are git repositories.

## Use

| Command                            | Looks for                                                       |
| ---------------------------------- | --------------------------------------------------------------- |
| `/tidy:storage`                    | Everything, with projects unchanged for 30 days                 |
| `/tidy:storage docker`             | Only Docker                                                     |
| `/tidy:storage caches`             | Only developer caches                                           |
| `/tidy:storage apps`               | Only caches of browsers and other apps                          |
| `/tidy:storage trash`              | Only the Trash                                                  |
| `/tidy:storage ~/code`             | The same, with projects only in that folder                     |
| `/tidy:storage unused for 90 days` | Everything, with projects unchanged for 90 days                 |
| `/tidy:storage keep ~/code/shop`   | Nothing. It never touches that folder from now on               |
| `/tidy:storage history`            | Nothing. It shows what was deleted before                       |

Scanning changes nothing. Claude shows what it found, you choose, and Claude Code asks for your
permission before anything is deleted, unless your settings allow it already.

## What It Can Delete

| Group    | Folders                                                                                         |
| -------- | ----------------------------------------------------------------------------------------------- |
| Projects | `node_modules`, `.venv`, `venv`, `.next`, `.nuxt`, `.svelte-kit`, `.parcel-cache`, `.turbo`, `.tox`, `.nox`, `.gradle`, `.build`, `.dart_tool`, `Pods`, `target` of Cargo and Maven, `build` of Gradle |
| Caches   | npm, Yarn, pip, Go builds, Cargo, Gradle, CocoaPods, Playwright, Puppeteer, Hugging Face, Xcode DerivedData and device support |
| Apps     | Caches of Chrome, Brave, Edge, Firefox, Spotify, and on macOS VS Code, Slack, and Discord. Not on Windows |
| Trash    | Everything in it. Not on Windows                                                                |

For Docker, Claude offers the build cache first, then unused images and stopped containers, and says
what each one costs you. It is told never to delete volumes, which hold data such as databases.

For uv, pnpm, Go modules, Homebrew, and iOS simulators it shows the size and the tool's own
cleanup command, because deleting their files directly can break things.

## Safety

- A project folder counts only if the file that recreates it is beside it, such as `package.json`
  beside `node_modules`.
- In a git repository, git must ignore everything in the folder, so tracked and new files are safe.
  Without git, folders called `build` are left alone, and `target` too unless Cargo made it.
- A folder is left alone if another git repository is inside, such as an editable install in `.venv`,
  or if a `build` or `target` folder has a database file in it.
- Links, hidden folders, and system folders such as `Library` and `Applications` are not searched for
  projects. A program you unpacked elsewhere can look like a project, so check the list.
- Everything except the Trash and some Docker data can be made again. Claude never suggests the Trash by
  itself.
- An app's cache is deleted only while the app is closed. Apps that keep real data in their cache folder,
  such as JetBrains IDEs, are left alone.
- Paths you chose to keep are never deleted. If that list can't be read, nothing is. It doesn't apply to
  Docker and the other tools' own commands.
- If one path isn't allowed, nothing is deleted.
- Deleting is permanent and doesn't move anything to the Trash. Changes you made by hand inside these folders,
  such as packages installed without listing them, are lost.

## Privacy

The scan runs on your computer and sends nothing itself. The folder names and sizes it prints become
part of your Claude Code conversation. Of the Trash, it prints only the size and number of items.
The keep list and the history of deleted folders are text files in `~/.config/tidy`.

## Troubleshooting

- **No permission to look at the Trash:** macOS protects it. Empty it in Finder.
- **Docker did not answer:** start Docker, then run the command again.
- **Less was freed than shown:** some files share their storage with copies elsewhere, and macOS can
  keep deleted files in local snapshots for a while.
- **A project is missing:** it changed recently, is in a hidden folder, or one of the rules under
  [Safety](#safety) protects it. Often the build folder is missing from `.gitignore`. For current
  projects, ask for them, such as `/tidy:storage ~/code, even current projects`.
- **macOS asks for access to Documents or Downloads:** the scan looks for projects there. Refuse, or
  name a folder, to leave them out.
- See exactly what Claude is given, from a clone of this repository:
  `python3 plugins/tidy/src/tidy.py scan`.

## Develop

```bash
cd plugins/tidy
python3 -m unittest discover -s tests
ruff check .
ruff format --check .
claude --plugin-dir .   # try it in a session
```

| Module                    | Responsibility                                            |
| ------------------------- | --------------------------------------------------------- |
| `skills/storage/SKILL.md` | Tells Claude how to scan, ask, and delete                 |
| `storage/rules.py`        | Decides what may be deleted                               |
| `storage/records.py`      | Stores the keep list and the history                      |
| `storage/scan.py`         | Finds and measures it                                     |
| `storage/tools.py`        | Reports storage that only other tools can clean           |
| `storage/cli.py`          | Prints the scan, and deletes the chosen folders           |

## Credits

The keep list and the history are inspired by [Mole](https://github.com/tw93/mole), a much larger cleaner
that also uninstalls apps and explores your disk.

## License

MIT. See [LICENSE](LICENSE).
