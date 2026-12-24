# Claude Code status line

[Both status lines](../README.md) · [Bash](./statusline.sh) · [Python](./claude_statusline.py) · [Client documentation](https://code.claude.com/docs/en/statusline)

<picture>
  <source media="(max-width: 640px)" srcset="compact.png">
  <img alt="Claude Code · 34% context used, 17% of the five-hour limit and 60% of the weekly limit used" src="preview.png">
</picture>

One line shows the model, effort, context used, Git changes and the percentage **used** in each rate limit window.

<details>
<summary>Plain text at full width and 40 columns</summary>

```text
Sonnet (high) | Ctx: 34% | ⎇ main | (+12,-3) | 5h: 17% → 2h 14m | Wk: 60% → 3d 4h
```

```text
Sonnet C34% 5h:17%(2h14m) W:60%(3d4h)
```

</details>

## Install

Choose one command. The Bash version includes Git details. [Portable Python](#portable-python) needs no external tools. For native Windows, go to [Windows](#windows).

### macOS, Linux and WSL

The full version requires Bash 3.2+, [jq](https://jqlang.org/), date and optionally Git. If jq is missing, the launcher uses `python3` and the adjacent `claude_statusline.py` when both are available.

Clone the project outside your CLI configuration directory. Skip this step if you already have a checkout.

```sh
git clone https://github.com/ly87ing/cli-statuslines.git "$HOME/.local/share/cli-statuslines"
cd "$HOME/.local/share/cli-statuslines"
```

Merge the following entry into `~/.claude/settings.json`. Keep any other settings you already have.

```json
{
  "statusLine": {
    "type": "command",
    "command": "bash \"$HOME/.local/share/cli-statuslines/claude-code/statusline.sh\"",
    "padding": 0
  }
}
```

### Portable Python

Requires Python 3.9+. Use this command with the same checkout or download [claude_statusline.py](claude_statusline.py) alone and adjust the path. This variant uses the JSON input and local clock, skips Git and never opens the settings file.

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 -I -B -S \"$HOME/.local/share/cli-statuslines/claude-code/claude_statusline.py\"",
    "padding": 0
  }
}
```

### Windows

Save the repository in `C:/Tools/cli-statuslines` or substitute your own location. Merge this entry into the settings file in your user profile. Use forward slashes so the command works through Git Bash and PowerShell. If your Python 3.9+ interpreter is available as `python`, replace `py -3` with `python`.

```json
{
  "statusLine": {
    "type": "command",
    "command": "py -3 -I -B -S \"C:/Tools/cli-statuslines/claude-code/claude_statusline.py\"",
    "padding": 0
  }
}
```

## Reading the display

[Claude Code supplies the terminal width](https://code.claude.com/docs/en/statusline#size-output-to-the-terminal) in `COLUMNS`. Both variants reserve four columns for the interface at the default padding of zero. Use [display options](../README.md#compatibility) to override the width, disable color or switch to ASCII.

| Display | Source |
| --- | --- |
| Model and effort | `model.display_name` or `model.id`, plus `effort.level`. If effort is missing, only the Bash version checks the model-specific and global effort settings in `$CLAUDE_CONFIG_DIR/settings.json`, defaulting to `~/.claude/settings.json`. |
| Ctx | Percentage of the context window used, supplied by Claude Code. |
| Git (Bash only) | Branch or detached commit and tracked line changes against `HEAD`. Untracked files and submodule changes are excluded. |
| 5h and Wk | Percentage **used** in each window. The countdown uses the local clock and the window's `resets_at` timestamp. |

Missing fields stay hidden. The countdown updates whenever Claude Code runs the script. It has no timer of its own. Claude Code controls its own network activity.

Git runs in the reported workspace. The script disables Git transports, lazy fetching, external diff drivers, text conversion, filesystem monitors and automatic index refresh for its commands. A repository can still configure local helpers such as clean filters.

To skip all Git commands, set `STATUSLINE_GIT=0` in the status line command.

```json
{
  "statusLine": {
    "type": "command",
    "command": "STATUSLINE_GIT=0 bash \"$HOME/.local/share/cli-statuslines/claude-code/statusline.sh\"",
    "padding": 0
  }
}
```

Set `NO_COLOR=1` to disable ANSI colors. Both options can be combined.

## Offline preview

Run this example from the repository root in a UTF-8 POSIX shell. It uses fictional values and works without a live session.

```sh
echo '{"model":{"display_name":"Sonnet"},"effort":{"level":"high"},"context_window":{"used_percentage":34},"rate_limits":{"five_hour":{"used_percentage":17}}}' |
  bash claude-code/statusline.sh
echo
```

## Uninstall

Remove the `statusLine` entry or restore your previous one.
