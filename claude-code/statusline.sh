#!/bin/bash
# Claude Code supplies context and usage via stdin. Never query a usage API.
if ! command -v jq >/dev/null 2>&1; then
  dir=${BASH_SOURCE[0]%/*}
  [[ $dir != "${BASH_SOURCE[0]}" ]] || dir=.
  if [[ -f "$dir/claude_statusline.py" ]] && command -v python3 >/dev/null 2>&1; then
    exec python3 -I -B -S "$dir/claude_statusline.py"
  fi
  exit 0
fi

# The byte count in the C locale is a conservative upper bound for UTF-8 cells.
export LC_ALL=C
width=120
if [[ ${STATUSLINE_WIDTH:-} =~ ^[0-9]{1,5}$ ]] && (( 10#$STATUSLINE_WIDTH > 0 )); then
  width=$((10#$STATUSLINE_WIDTH))
elif [[ ${COLUMNS:-} =~ ^[0-9]{1,5}$ ]] && (( 10#$COLUMNS > 0 )); then
  width=$((10#$COLUMNS - 4))
  ((width > 0)) || exit 0
fi
ascii=0
arrow='→' branch_icon='⎇'
# Bash creates its own unexported TERM=dumb even when the caller omitted TERM.
if [[ ${TERM:-} == dumb && $(declare -p TERM) == 'declare -x '* ]]; then
  NO_COLOR=1
  ascii=1
fi
if [[ ${STATUSLINE_ASCII:-} == 1 || $ascii == 1 ]]; then
  ascii=1
  arrow='->' branch_icon='git'
fi

# Reject terminal control sequences and ignore fields with unexpected types.
IFS=$'\x1f' read -r model_id model dir ctx h5 h5r wk wkr effort < <(jq -sr --arg ascii "$ascii" '
  def obj: if type == "object" then . else {} end;
  def text: if type == "string" and (test("[\u0000-\u001f\u007f-\u009f\u2028-\u202e\u2066-\u2069]") | not)
            then . else "" end;
  def display: text | if $ascii == "1" then gsub("[^ -~]"; "?") else . end;
  def pct: if type == "number" and . >= 0 and . <= 100 then tostring else "" end;
  def epoch: if type == "number" and . >= 0 and . < 1e12 then tostring else "" end;
  select(length == 1) | .[0] | obj |
  (.model | obj) as $m | (.rate_limits | obj) as $limits |
  ($limits.five_hour | obj) as $h | ($limits.seven_day | obj) as $w |
  [
    ($m.id | text), (($m.display_name | display) as $name |
       if $name == "" then $m.id | display else $name end),
    (((.workspace | obj).current_dir // .cwd) | text),
    ((.context_window | obj).used_percentage | pct),
    ($h.used_percentage | pct), ($h.resets_at | epoch),
    ($w.used_percentage | pct), ($w.resets_at | epoch),
    ((.effort | obj).level | display)
  ] | join("\u001f")' 2>/dev/null) || exit 0
effort=${effort%$'\r'}

pct() { printf '%.0f%%' "$1"; }

countdown() {
  local t=${1%.*} d now
  [[ $t =~ ^[0-9]{1,12}$ ]] || return 0
  now=$(date +%s 2>/dev/null) || return 0
  [[ $now =~ ^[0-9]{1,12}$ ]] || return 0
  d=$((10#$t - 10#$now)); ((d >= 0)) || d=0
  if ((d >= 86400)); then echo "$((d/86400))d $((d%86400/3600))h"
  elif ((d >= 3600)); then echo "$((d/3600))h $((d%3600/60))m"
  else echo "$((d/60))m"; fi
}

# Older versions may omit effort. Only read the local fallback when needed.
settings="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
if [[ -n $model && -z $effort && -f $settings ]]; then
  effort=$(jq -r --arg m "$model_id" '
    (.modelSettings[$m].effortLevel // .effortLevel // empty)
    | strings | select(test("^[a-zA-Z0-9_-]+$"))' "$settings" 2>/dev/null)
  effort=${effort%$'\r'}
fi

local_git() {
  GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL='' GIT_OPTIONAL_LOCKS=0 GIT_TERMINAL_PROMPT=0 \
    git -C "$dir" -c core.fsmonitor=false -c diff.autoRefreshIndex=false "$@" 2>/dev/null
}

branch='' changes=''
if [[ ${STATUSLINE_GIT:-1} != 0 && -n $dir ]] && command -v git >/dev/null 2>&1 &&
    ref=$(local_git symbolic-ref --short -q HEAD || local_git rev-parse --short HEAD); then
  ref=${ref%$'\r'}
  if [[ -n $ref && ! $ref =~ [[:cntrl:]] ]]; then
    if (( !ascii )) || [[ ! $ref =~ [^[:print:]] ]]; then branch="$branch_icon $ref"; fi
    stat=$(local_git diff --shortstat --no-ext-diff --no-textconv --ignore-submodules=all HEAD --)
    if [[ -n $stat ]]; then
      ins=0 del=0
      [[ $stat =~ ([0-9]+)\ insertion ]] && ins=${BASH_REMATCH[1]}
      [[ $stat =~ ([0-9]+)\ deletion ]] && del=${BASH_REMATCH[1]}
      changes="(+$ins,-$del)"
    fi
  fi
fi
[[ -n $ctx ]] && ctx=$(pct "$ctx")
[[ -n $h5 ]] && h5=$(pct "$h5")
[[ -n $wk ]] && wk=$(pct "$wk")
hreset=$(countdown "$h5r")
wreset=$(countdown "$wkr")

# Fit whole fields before adding escape sequences. Never cut a number in half.
add() {
  local field=$2 styled
  [[ -n $field ]] || return 0
  if (( level == 5 && size + ${#sep} + ${#field} > width )); then return 0; fi
  size=$((size + ${#sep} + ${#field}))
  if [[ -n ${NO_COLOR:-} ]]; then
    output+="$sep$field"
  else
    [[ -z $sep ]] || output+=$'\033[0;38;2;188;188;188m'"$sep"
    printf -v styled '\033[1;38;2;%sm%s\033[0m' "$1" "$field"
    output+="$styled"
  fi
  sep=$join
}

for level in 0 1 2 3 4 5; do
  output='' sep='' size=0 join=' | '
  if ((level <= 2)); then
    [[ -n $model ]] && add '95;215;255' "$model${effort:+ ($effort)}"
    [[ -n $ctx ]] && add '255;255;255' "Ctx: $ctx"
    ((level < 2)) && add '255;135;215' "$branch"
    ((level == 0)) && add '255;215;95' "$changes"
    [[ -n $h5 ]] && add '135;255;95' "5h: $h5${hreset:+ $arrow $hreset}"
    [[ -n $wk ]] && add '175;135;255' "Wk: $wk${wreset:+ $arrow $wreset}"
  else
    join=' '
    ((level == 3)) && add '95;215;255' "$model"
    [[ -n $ctx ]] && add '255;255;255' "C$ctx"
    hrs='' wrs=''
    if ((level < 5)); then
      [[ -n $hreset ]] && hrs="(${hreset// /})"
      [[ -n $wreset ]] && wrs="(${wreset// /})"
    fi
    [[ -n $h5 ]] && add '135;255;95' "5h:$h5$hrs"
    [[ -n $wk ]] && add '175;135;255' "W:$wk$wrs"
  fi
  if ((size > 0 && size <= width)); then printf '%s' "$output"; exit 0; fi
done
# A model-only payload may still have a short model but an oversized effort.
if ((${#model} > 0 && ${#model} <= width)); then printf '%s' "$model"; fi
exit 0
