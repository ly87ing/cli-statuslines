# Claude Code status line

[Both status lines](../README.md) · [Source](./statusline.sh) · [Client documentation](https://code.claude.com/docs/en/statusline)

![Claude Code terminal preview](preview.png)

One line shows the model, effort, context used, Git changes and the percentage **used** in each rate limit window.

<details>
<summary>Plain text</summary>

```text
Sonnet (high) | Ctx: 34% | ⎇ main | (+12,-3) | 5h: 17% → 2h 14m | Wk: 60% → 3d 4h
```

</details>

## Install

Requires Bash 3.2+, [jq](https://jqlang.org/), date and optionally Git.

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
    "command": "STATUSLINE_GIT=0 bash \"$HOME/.local/share/cli-statuslines/claude-code/statusline.sh\"",
    "padding": 0
  }
}
```

Set `NO_COLOR=1` to disable ANSI colors. Both options can be combined.

## Offline preview

Run this example from the repository root in a UTF-8 terminal. It uses fictional values and works without a live session.

```sh
echo '{"model":{"display_name":"Sonnet"},"effort":{"level":"high"},"context_window":{"used_percentage":34},"rate_limits":{"five_hour":{"used_percentage":17}}}' |
  bash claude-code/statusline.sh
echo
```

## Uninstall

Remove the `statusLine` entry or restore your previous one.
