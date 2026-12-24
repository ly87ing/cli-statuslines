# Antigravity CLI (agy) status line

[Both status lines](../README.md) · [Source](./statusline.py) · [Client documentation](https://antigravity.google/docs/cli/statusline/)

<picture>
  <source media="(max-width: 640px)" srcset="compact.png">
  <img alt="Antigravity CLI (agy) · 35% context used, 84% of five-hour and 72% of weekly quota remaining" src="preview.png">
</picture>

The first line shows agent activity, context used and tasks. The second shows quota **remaining** and the time until reset.

<details>
<summary>Plain text at 110, 70 and 40 columns</summary>

```text
⚙ WORK │ Gemini Pro │ ███▒······ 35.0% │ [plan] │ demo │ sub:1 bg:2 │ $0.36
Quota 5h 84% ↻2h14m │ Weekly 72% ↻3d4h
```

```text
⚙ WORK │ Gemini Pro │ CTX 35% │ [plan] │ sub:1 bg:2
Quota 5h 84% (2h14m) │ Weekly 72% (3d4h)
```

```text
⚙ WORK │ Gemini Pro │ CTX 35%
Quota 5h 84% (2h14m) │ Weekly 72% (3d4h)
```

</details>

## Install

Requires Python 3.9+ with only the standard library. You can also download [statusline.py](statusline.py) alone and adjust the path. For native Windows, go to [Windows](#windows).

### macOS, Linux and WSL

Clone the project outside your CLI configuration directory. Skip this step if you already have a checkout.

```sh
git clone https://github.com/ly87ing/cli-statuslines.git "$HOME/.local/share/cli-statuslines"
cd "$HOME/.local/share/cli-statuslines"
```

Merge the following entry into `~/.gemini/antigravity-cli/settings.json`. Keep any other settings you already have.

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 -I -B -S \"$HOME/.local/share/cli-statuslines/antigravity-cli/statusline.py\"",
    "enabled": true
  }
}
```

### Windows

Save the repository in `C:/Tools/cli-statuslines` or substitute your own location. Merge this entry into `%USERPROFILE%/.gemini/antigravity-cli/settings.json`. If your Python 3.9+ interpreter is available as `python`, replace `py -3` with `python`.

```json
{
  "statusLine": {
    "type": "command",
    "command": "py -3 -I -B -S \"C:/Tools/cli-statuslines/antigravity-cli/statusline.py\"",
    "enabled": true
  }
}
```

## Reading the display

The Python renderer gets its session data from stdin. It extracts the folder name from a string and reads no workspace files, settings or credentials. It uses [the client's `terminal_width` value](https://antigravity.google/docs/cli/statusline/), then `COLUMNS`, then 100 columns. [Display options](../README.md#compatibility) let you override the width, disable color or switch to ASCII.

| Item | How to read it |
| --- | --- |
| Context | Percentage used. The bar turns yellow at 60% and red at 85%. |
| Tasks | `sub` counts running subagents. `bg` shows the background task count. |
| Cost | Estimated USD supplied by the CLI, shown on wide terminals when positive. |
| Quota | Each enabled bucket shows the fraction remaining as a percentage or the remaining amount. Yellow means 40% or less remains, red means 15% or less. |
| Countdown | Formatted from `reset_in_seconds` or an ISO 8601 `reset_time` with a time zone. It updates when the CLI supplies a new snapshot. |

If quota data is absent, the text suggesting `/usage` is only a hint. The script never runs that command. Antigravity CLI handles its own network traffic independently.

## Offline preview

Run this example from the repository root in a UTF-8 POSIX shell. It uses fictional values and works without a live session.

```sh
python3 -I -B -S antigravity-cli/statusline.py <<'JSON'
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

## Uninstall

Remove the `statusLine` entry or restore your previous one.
