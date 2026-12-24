# CLI Statuslines

**[Install for Claude Code](claude-code/README.md#install)** · **[Install for Antigravity CLI (agy)](antigravity-cli/README.md#install)**

Each script reads a JSON snapshot from its CLI, prints the status line and exits. Neither script calls an API or polls for updates. The clients manage their own network activity.

## Claude Code

[![Claude Code — Sonnet, 34% context used, branch main, 17% of the five-hour limit and 60% of the weekly limit used](claude-code/preview.png)](claude-code/README.md)

One line shows model, effort, context, Git changes and reset times. **5h and Wk show quota used.**

[Claude Code setup](claude-code/README.md) · [Bash script](claude-code/statusline.sh) · [Offline example](claude-code/README.md#offline-preview)

## Antigravity CLI (agy)

[![Antigravity CLI — working, 35% context used, 84% of the five-hour quota and 72% of the weekly quota remaining](antigravity-cli/preview.png)](antigravity-cli/README.md)

Two lines show agent activity, context, tasks, cost and reset times. **Quota shows how much remains.**

[Antigravity CLI setup](antigravity-cli/README.md) · [Python script](antigravity-cli/statusline.py) · [Offline example](antigravity-cli/README.md#offline-preview)

## Existing installations

The original `claude-statusline` repository is now `cli-statuslines`. Keep your current checkout and settings. The root paths `statusline.sh` and `statusline.py` are compatibility symlinks. For a standalone download, use the script links above.

To update a checkout that still uses the old remote, run this in that checkout.

```sh
git remote set-url origin https://github.com/ly87ing/cli-statuslines.git
```

## Tests

Run both suites with Python 3.9+, Bash, jq and Git.

```sh
python3 -B -m unittest discover -s tests -v
```

The tests use synthetic input, a temporary home and a disposable local repository. A Python audit hook checks for file access, network calls and subprocesses during Antigravity rendering.

## License

[MIT](LICENSE)
