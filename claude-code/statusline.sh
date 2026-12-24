#!/bin/bash
# Claude Code supplies context and usage via stdin. Never query a usage API.
export LC_ALL=C

# Keep control characters out of the terminal and the field separator.
IFS=$'\x1f' read -r model_id model dir ctx h5 h5r wk wkr effort < <(jq -r '
  def text: if type == "string" and (test("[\u0000-\u001f\u007f-\u009f]") | not)
            then . else "" end;
  def num: if type == "number" then tostring else "" end;
  [
    (.model.id | text),
    (.model.display_name | text),
    ((.workspace.current_dir // .cwd) | text),
    (.context_window.used_percentage | num),
    (.rate_limits.five_hour.used_percentage | num),
    (.rate_limits.five_hour.resets_at | num),
    (.rate_limits.seven_day.used_percentage | num),
    (.rate_limits.seven_day.resets_at | num),
    (.effort.level | text)
  ] | join("\u001f")' 2>/dev/null) || exit 0

separator=''
add() {
  if [ -n "${NO_COLOR:-}" ]; then
    printf '%s%s' "$separator" "$2"
    separator=' | '
  else
    printf '%s\033[1;38;2;%sm%s\033[0m' "$separator" "$1" "$2"
    separator=$'\033[0;38;2;188;188;188m | '
  fi
}

pct() { printf '%.0f%%' "$1"; }

countdown() { # $1 = epoch seconds -> "2h 14m" / "3d 4h" / "12m"
  local t=${1%.*} d
  [[ $t =~ ^[0-9]{1,12}$ ]] || return 0
  d=$(( 10#$t - $(date +%s) )); [ "$d" -lt 0 ] && d=0
  if [ "$d" -ge 86400 ]; then echo "$((d/86400))d $((d%86400/3600))h"
  elif [ "$d" -ge 3600 ]; then echo "$((d/3600))h $((d%3600/60))m"
  else echo "$((d/60))m"; fi
}

# Older versions may omit effort. Only read the local fallback when needed.
settings="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
if [ -n "$model" ] && [ -z "$effort" ] && [ -f "$settings" ]; then
  effort=$(jq -r --arg m "$model_id" '
    (.modelSettings[$m].effortLevel // .effortLevel // empty)
    | strings | select(test("^[a-zA-Z0-9_-]+$"))' "$settings" 2>/dev/null)
fi
[ -n "$model" ] && add '95;215;255' "$model${effort:+ ($effort)}"
[ -n "$ctx" ] && add '255;255;255' "Ctx: $(pct "$ctx")"

local_git() {
  GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL='' GIT_OPTIONAL_LOCKS=0 GIT_TERMINAL_PROMPT=0 \
    git -C "$dir" -c core.fsmonitor=false -c diff.autoRefreshIndex=false "$@" 2>/dev/null
}

if [ "${STATUSLINE_GIT:-1}" != 0 ] && [ -n "$dir" ] &&
    branch=$(local_git symbolic-ref --short -q HEAD || local_git rev-parse --short HEAD); then
  add '255;135;215' "⎇ $branch"
  stat=$(local_git diff --shortstat --no-ext-diff --no-textconv --ignore-submodules=all HEAD --)
  if [ -n "$stat" ]; then
    ins=0 del=0
    [[ $stat =~ ([0-9]+)\ insertion ]] && ins=${BASH_REMATCH[1]}
    [[ $stat =~ ([0-9]+)\ deletion ]] && del=${BASH_REMATCH[1]}
    add '255;215;95' "(+$ins,-$del)"
  fi
fi

if [ -n "$h5" ]; then
  s="5h: $(pct "$h5")"; c=$(countdown "$h5r"); [ -n "$c" ] && s+=" → $c"
  add '135;255;95' "$s"
fi
if [ -n "$wk" ]; then
  s="Wk: $(pct "$wk")"; c=$(countdown "$wkr"); [ -n "$c" ] && s+=" → $c"
  add '175;135;255' "$s"
fi
