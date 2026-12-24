# CLI Statuslines

**[Install for Claude Code](claude-code/README.md#install)** · **[Install for Antigravity CLI (agy)](antigravity-cli/README.md#install)**

Each script reads a JSON snapshot from its CLI, prints the status line and exits. Neither script calls an API or polls for updates. The clients manage their own network activity.

## Claude Code

<picture>
  <source media="(max-width: 640px)" srcset="claude-code/compact.png">
  <img alt="Claude Code · 34% context used, 17% of the five-hour limit and 60% of the weekly limit used" src="claude-code/preview.png">
</picture>

One line shows model, effort, context, Git changes and reset times. **5h and Wk show quota used.**

[Claude Code setup](claude-code/README.md) · [Bash with Git](claude-code/statusline.sh) · [Portable Python](claude-code/claude_statusline.py) · [40-column preview](claude-code/compact.png)

## Antigravity CLI (agy)

<picture>
  <source media="(max-width: 640px)" srcset="antigravity-cli/compact.png">
  <img alt="Antigravity CLI (agy) · 35% context used, 84% of five-hour and 72% of weekly quota remaining" src="antigravity-cli/preview.png">
</picture>

Two lines show agent activity, context, tasks, cost and reset times. **Quota shows how much remains.**

[Antigravity CLI setup](antigravity-cli/README.md) · [Python script](antigravity-cli/statusline.py) · [40-column preview](antigravity-cli/compact.png)

## Compatibility

| Environment | Claude Code | Antigravity CLI (agy) |
| --- | --- | --- |
| macOS, Linux, WSL | [Bash + jq](claude-code/README.md#install) for Git details, or [Python](claude-code/README.md#portable-python) | [Python](antigravity-cli/README.md#install) |
| Native Windows | [Python](claude-code/README.md#windows) | [Python](antigravity-cli/README.md#windows) |

Both Python scripts work as standalone files with Python 3.9+ and its standard library. They use no Git commands or local settings. The Bash version uses local Git by default and falls back to the adjacent Python script if jq is missing.

Both clients supply a display width. As space runs out, the scripts shorten or hide fields to keep percentages readable. In a narrow Claude Code display, `C` means context used and `W` means weekly usage. In Antigravity, `+2` means two more quota buckets are hidden.

| Environment variable | Effect |
| --- | --- |
| `STATUSLINE_WIDTH=40` | Override the available output width in terminal cells. |
| `NO_COLOR=1` | Disable ANSI colors. |
| `STATUSLINE_ASCII=1` | Use ASCII symbols and replace non-ASCII text with question marks. |
| `TERM=dumb` | Use ASCII without colors. |
| `STATUSLINE_GIT=0` | Skip Git commands in the Claude Code Bash script. |

Set these in the command environment. A font that renders some symbols double-width may need a smaller width or ASCII mode.

## Existing installations

The original `claude-statusline` repository is now `cli-statuslines`. Keep your current checkout and settings. The root paths `statusline.sh` and `statusline.py` are small launchers that work in Git checkouts and ZIP downloads. Keep the subdirectories beside them. For a single-file download, use a script linked above.

To update a checkout that still uses the old remote, run this in that checkout.

```sh
git remote set-url origin https://github.com/ly87ing/cli-statuslines.git
```

## Tests

Run both suites with Python 3.9+, Bash, jq and Git.

```sh
python3 -B -m unittest discover -s tests -v
```

The tests use synthetic input, a temporary home and a disposable local repository. A Python audit hook checks both Python scripts for file access, network calls and subprocesses during rendering. On Windows, run `py -3 -B -m unittest discover -s tests -v`. The POSIX Bash tests skip automatically.

## License

[MIT](LICENSE)
