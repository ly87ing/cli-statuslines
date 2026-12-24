# Claude Statusline

A single Bash script for [Claude Code's status line](https://code.claude.com/docs/en/statusline). See the current model, effort, context usage, Git changes and time until your usage limits reset.

```text
Sonnet (high) | Ctx: 34% | ⎇ main | (+12,-3) | 5h: 17% → 2h 14m | Wk: 60% → 3d 4h
```

The script makes **no API calls**. It reads the JSON Claude Code supplies on standard input and exits after each render. It never launches Claude, polls a usage endpoint, or stores session data.

## Install

Requires Bash 3.2 or newer, [jq](https://jqlang.org/) and `date`. Git is optional for rendering. Keep the checkout outside your Claude configuration directory.

```sh
git clone https://github.com/ly87ing/claude-statusline.git "$HOME/.local/share/claude-statusline"
```

Try it with sample data in your terminal. This works without a Claude session.

```sh
echo '{"model":{"display_name":"Sonnet"},"effort":{"level":"high"},"context_window":{"used_percentage":34},"rate_limits":{"five_hour":{"used_percentage":17}}}' |
  bash "$HOME/.local/share/claude-statusline/statusline.sh"
echo
```

Merge the `statusLine` entry into your existing `~/.claude/settings.json`. Keep any other settings. If you already have a status line, save its entry so you can restore it later.

```json
{
  "statusLine": {
    "type": "command",
    "command": "bash \"$HOME/.local/share/claude-statusline/statusline.sh\"",
    "padding": 0
  }
}
```

To disable it, remove just this entry or restore your previous one.

## What the script reads

| Display | Source |
| --- | --- |
| Model and effort | `model.display_name` and `effort.level`. If effort is missing, the script checks the model-specific and global effort settings in `$CLAUDE_CONFIG_DIR/settings.json`, defaulting to `~/.claude/settings.json`. |
| Ctx | Percentage of the context window used, supplied by Claude Code. |
| Git | Branch or detached commit and tracked line changes against `HEAD`. Untracked files and submodule changes are excluded. |
| 5h and Wk | Percentage **used** in each window. The countdown uses the local clock and the window's `resets_at` timestamp. |

Missing fields stay hidden. The countdown updates whenever Claude Code runs the script. It has no timer of its own. Claude Code controls its own network activity.

Git runs in the reported workspace. The script disables Git transports, lazy fetching, external diff drivers, text conversion, filesystem monitors and automatic index refresh for its commands. A repository can still configure local helpers such as clean filters.

To skip all Git commands, set `STATUSLINE_GIT=0` in the status line command.

```json
{
  "statusLine": {
    "type": "command",
    "command": "STATUSLINE_GIT=0 bash \"$HOME/.local/share/claude-statusline/statusline.sh\"",
    "padding": 0
  }
}
```

Set `NO_COLOR=1` to disable ANSI colors. Both options can be combined.

## Tests

Run `python3 tests/test_statusline.py` from this checkout with Python 3.9+ and Git. The tests use synthetic JSON, a temporary home and a local test repository.

## License

[MIT](LICENSE)
