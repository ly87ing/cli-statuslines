# CLI Statuslines

Local status line scripts for [Claude Code](https://code.claude.com/docs/en/statusline) and [Antigravity CLI](https://antigravity.google/docs/cli/statusline/). Each script reads a JSON snapshot on stdin, prints its display, and exits. Neither script calls an API, polls for updates, launches an AI client, or saves a session.

| Client | Script | Quota numbers | Requirements |
| --- | --- | --- | --- |
| [Claude Code](#claude-code) | [statusline.sh](statusline.sh) | **Used** over 5 hours and 7 days | Bash 3.2+, [jq](https://jqlang.org/), date, optional Git |
| [Antigravity CLI](#antigravity-cli) | [statusline.py](statusline.py) | **Remaining** in each quota bucket | Python 3.9+ standard library |

Both displays show **context used**. The quota percentages move in opposite directions.

**Claude Code**

```text
Sonnet (high) | Ctx: 34% | ⎇ main | (+12,-3) | 5h: 17% → 2h 14m | Wk: 60% → 3d 4h
```

**Antigravity CLI**

```text
⚙ WORK │ Gemini Pro │ ███▒······ 35.0% │ [plan] │ demo │ sub:1 bg:2 │ $0.36
Quota 5h 84% ↻2h14m │ Weekly 72% ↻3d4h
```

On a narrow terminal, the same input fits into a shorter display.

```text
⚙ WORK │ Gemini Pro │ CTX 35% │ [plan] │ sub:1 bg:2
Quota 5h 84% (2h14m) │ Weekly 72% (3d4h)
```

## Install

Clone once, outside both clients' configuration directories. Each script works on its own.

```sh
git clone https://github.com/ly87ing/cli-statuslines.git "$HOME/.local/share/cli-statuslines"
cd "$HOME/.local/share/cli-statuslines"
```

If you already installed `claude-statusline`, keep your existing checkout and settings. The Bash script is still at the repository root. To update the remote, run `git remote set-url origin https://github.com/ly87ing/cli-statuslines.git` from the old checkout. In the examples below, substitute your existing checkout path for `$HOME/.local/share/cli-statuslines`.

Choose the entry for your client. Merge it into the existing settings file, keeping your other keys. To undo the change, remove that entry or restore your previous one.

## Claude Code

Use this entry in `~/.claude/settings.json`.

```json
{
  "statusLine": {
    "type": "command",
    "command": "bash \"$HOME/.local/share/cli-statuslines/statusline.sh\"",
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
    "command": "STATUSLINE_GIT=0 bash \"$HOME/.local/share/cli-statuslines/statusline.sh\"",
    "padding": 0
  }
}
```

Set `NO_COLOR=1` to disable ANSI colors. Both options can be combined.

## Antigravity CLI

Use this entry in `~/.gemini/antigravity-cli/settings.json`.

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 -I -B -S \"$HOME/.local/share/cli-statuslines/statusline.py\"",
    "enabled": true
  }
}
```

The Python renderer gets all its data from stdin. It extracts the folder name from a string and reads no workspace files, settings or credentials.

| Item | How to read it |
| --- | --- |
| Context | Percentage used. The bar turns yellow at 60% and red at 85%. |
| Tasks | `sub` counts running subagents. `bg` shows the background task count. |
| Cost | Estimated USD supplied by the CLI, shown on wide terminals when positive. |
| Quota | Each enabled bucket shows the fraction remaining as a percentage or the remaining amount. Yellow means 40% or less remains, red means 15% or less. |
| Countdown | Formatted from `reset_in_seconds`. It updates when the CLI supplies a new snapshot. |

If quota data is absent, the text suggesting `/usage` is only a hint. The script never runs that command. Antigravity CLI handles its own network traffic independently.

## Offline previews

Run these examples from the checkout in a UTF-8 terminal. Both use fictional values and work without a live session.

### Claude Code sample

```sh
echo '{"model":{"display_name":"Sonnet"},"effort":{"level":"high"},"context_window":{"used_percentage":34},"rate_limits":{"five_hour":{"used_percentage":17}}}' |
  bash statusline.sh
echo
```

### Antigravity CLI sample

```sh
python3 -I -B -S statusline.py <<'JSON'
{
  "agent_state": "working",
  "model": {"display_name": "Gemini Pro"},
  "context_window": {"used_percentage": 35},
  "cycle_mode": "plan",
  "workspace": {"current_dir": "/sample/demo"},
  "subagents": [{"status": "running"}],
  "task_count": 2,
  "cost": {"total_usd": 0.36},
  "terminal_width": 110,
  "quota": {
    "gemini-5h": {"remaining_fraction": 0.84, "reset_in_seconds": 8040},
    "gemini-weekly": {"remaining_fraction": 0.72, "reset_in_seconds": 273600}
  }
}
JSON
```

## Tests

Run both suites with Python 3.9+, Bash, jq and Git.

```sh
python3 -B -m unittest discover -s tests -v
```

The tests use synthetic input, a temporary home and a disposable local repository. A Python audit hook checks for file access, network calls and subprocesses during Antigravity rendering.

## License

[MIT](LICENSE)
