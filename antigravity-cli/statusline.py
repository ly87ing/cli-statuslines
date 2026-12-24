#!/usr/bin/env python3
"""Custom status line for Antigravity CLI (agy).

Displays:
  Line 1: Agent state, model, context window usage bar, mode/vcs/tasks/cost
  Line 2: Quota limits (weekly, 5h/hourly, credits, etc.) with remaining % and reset countdown
"""

import json
import os
import re
import sys

# ─── ANSI Colors (Standard 16-color palette) ─────────────────────────────────
R = "\033[0m"
B = "\033[1m"
D = "\033[2m"

FG_RED = "\033[31m"
FG_GREEN = "\033[32m"
FG_YELLOW = "\033[33m"
FG_BLUE = "\033[34m"
FG_MAGENTA = "\033[35m"
FG_CYAN = "\033[36m"
FG_WHITE = "\033[37m"

FG_GRAY = "\033[90m"
FG_BRIGHT_RED = "\033[91m"
FG_BRIGHT_GREEN = "\033[92m"
FG_BRIGHT_YELLOW = "\033[93m"
FG_BRIGHT_BLUE = "\033[94m"
FG_BRIGHT_MAGENTA = "\033[95m"
FG_BRIGHT_CYAN = "\033[96m"
FG_BRIGHT_WHITE = "\033[97m"

SEP = f"{FG_WHITE} │ {R}"


def fmt_duration(seconds):
    """Format seconds into compact countdown string like 6d11h, 4h32m, 45m."""
    if seconds is None:
        return ""
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return ""
    if s <= 0:
        return "now"
    days, rem = divmod(s, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d{hours}h" if hours else f"{days}d"
    if hours > 0:
        return f"{hours}h{mins}m" if mins else f"{hours}h"
    if mins > 0:
        return f"{mins}m"
    return f"{secs}s"


def fmt_tokens(n):
    """Format token count compactly (e.g. 142k, 1.0M)."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "0"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}k"
    return str(n)


def quota_color(pct):
    """Color based on remaining percentage (higher is healthier)."""
    if pct <= 15:
        return FG_BRIGHT_RED
    if pct <= 40:
        return FG_BRIGHT_YELLOW
    return FG_BRIGHT_GREEN


def usage_color(pct):
    """Color based on used percentage (lower is healthier)."""
    if pct >= 85:
        return FG_BRIGHT_RED
    if pct >= 60:
        return FG_BRIGHT_YELLOW
    return FG_BRIGHT_CYAN


def make_bar(pct, width=10, color=FG_BRIGHT_CYAN):
    pct = max(0.0, min(100.0, float(pct)))
    filled = int(pct * width / 100.0)
    rem = (pct * width) % 100.0
    chars = []
    for i in range(width):
        if i < filled:
            chars.append("█")
        elif i == filled and pct > 0:
            if rem >= 75:
                chars.append("▓")
            elif rem >= 50:
                chars.append("▒")
            elif rem >= 25:
                chars.append("░")
            else:
                chars.append("·")
        else:
            chars.append("·")
    return f"{color}{''.join(chars)}{R}"


def format_bucket_label(bucket_id, all_ids):
    """Convert raw quota bucket ID into a concise English label."""
    low = bucket_id.lower()

    # Determine time window suffix
    window = ""
    if "week" in low or "7d" in low:
        window = "Weekly"
    elif "5h" in low or "5-h" in low or "5_h" in low or "five" in low:
        window = "5h"
    elif "hour" in low or re.search(r"(^|[-_])\d+h($|[-_])", low):
        m = re.search(r"(?:^|[-_])(\d+)h(?:$|[-_])", low)
        window = f"{m.group(1)}h" if m else "Hourly"
    elif "day" in low or "daily" in low or "24h" in low:
        window = "Daily"
    elif "month" in low or "30d" in low:
        window = "Monthly"
    elif "credit" in low:
        window = "Credits"

    # Extract model/group prefix by stripping window tokens
    prefix = re.sub(
        r"[-_]?(weekly|week|7d|5-?hour|five[-_]?hour|hourly|daily|day|24h|monthly|month|30d|\d+h|quota|limit|bucket|credits?)[-_]?",
        " ",
        low,
    ).strip()
    prefix = re.sub(r"[-_\s]+", " ", prefix).strip()

    # Pretty-case common prefixes
    pretty_map = {
        "gemini": "Gemini",
        "gemini pro": "Pro",
        "gemini flash": "Flash",
        "pro": "Pro",
        "flash": "Flash",
        "claude": "Claude",
        "gpt": "GPT",
        "claude gpt": "Claude/GPT",
        "ai": "AI",
    }
    pretty_prefix = pretty_map.get(prefix, prefix.title() if prefix else "")

    if window:
        # If multiple buckets share the same window label, keep the prefix to distinguish them
        same_window_count = sum(
            1
            for bid in all_ids
            if (
                ("week" in bid.lower() or "7d" in bid.lower()) and window == "Weekly"
                or ("5h" in bid.lower() or "five" in bid.lower() or "hour" in bid.lower())
                and (window.endswith("h") or window == "Hourly")
                or ("day" in bid.lower() or "daily" in bid.lower() or "24h" in bid.lower()) and window == "Daily"
            )
        )
        if pretty_prefix and (same_window_count > 1 or pretty_prefix not in ("Gemini", "AI")):
            return f"{pretty_prefix} {window}"
        if pretty_prefix == "Gemini" and len(all_ids) > 2:
            return f"Gemini {window}"
        return window

    return bucket_id


def bucket_sort_key(item):
    """Sort buckets: 5h/hourly first, then weekly, then daily, then credits, then others."""
    bid = item[0].lower()
    if "5h" in bid or "five" in bid or "hour" in bid:
        group = 0
    elif "week" in bid or "7d" in bid:
        group = 1
    elif "day" in bid or "daily" in bid or "24h" in bid:
        group = 2
    elif "credit" in bid:
        group = 3
    else:
        group = 4
    return (group, bid)


def render_quota_line(quota, cols):
    if not isinstance(quota, dict) or not quota:
        return f"{FG_CYAN}Quota:{R} {FG_WHITE}syncing... (run /usage to refresh){R}"

    items = [
        (k, v)
        for k, v in quota.items()
        if isinstance(v, dict) and not v.get("disabled", False)
    ]
    if not items:
        return f"{FG_CYAN}Quota:{R} {FG_WHITE}none{R}"

    items.sort(key=bucket_sort_key)
    all_ids = [k for k, _ in items]
    compact = cols < 90

    parts = []
    for bid, info in items:
        label = format_bucket_label(bid, all_ids)
        rem_frac = info.get("remaining_fraction")
        rem_amt = info.get("remaining_amount")
        reset_sec = info.get("reset_in_seconds")

        if rem_frac is not None:
            pct = max(0.0, min(100.0, float(rem_frac) * 100.0))
            col = quota_color(pct)
            val_str = f"{col}{B}{pct:.0f}%{R}"
        elif rem_amt is not None:
            val_str = f"{FG_BRIGHT_CYAN}{B}{rem_amt}{R}"
        else:
            val_str = f"{FG_WHITE}--{R}"

        reset_str = fmt_duration(reset_sec)
        if reset_str:
            if compact:
                parts.append(f"{FG_BRIGHT_WHITE}{label}{R} {val_str} {FG_CYAN}({reset_str}){R}")
            else:
                parts.append(f"{FG_BRIGHT_WHITE}{label}{R} {val_str} {FG_CYAN}↻{reset_str}{R}")
        else:
            parts.append(f"{FG_BRIGHT_WHITE}{label}{R} {val_str}")

    return f"{FG_CYAN}Quota{R} " + SEP.join(parts)


def render_main_line(data, cols):
    parts = []

    # 1. Agent state
    state = data.get("agent_state") or "idle"
    state_map = {
        "idle": f"{FG_BRIGHT_GREEN}{B}● READY{R}",
        "working": f"{FG_BRIGHT_CYAN}{B}⚙ WORK{R}",
        "tool_use": f"{FG_BRIGHT_MAGENTA}{B}⚡ TOOL{R}",
        "reviewing": f"{FG_BRIGHT_YELLOW}{B}◈ REVIEW{R}",
        "error": f"{FG_BRIGHT_RED}{B}✖ ERR{R}",
        "initializing": f"{FG_GRAY}{B}◌ INIT{R}",
        "authenticating": f"{FG_BRIGHT_YELLOW}{B}🔑 AUTH{R}",
    }
    parts.append(state_map.get(state, f"{FG_WHITE}{B}● {state.upper()}{R}"))

    # 2. Model
    model = data.get("model") or {}
    model_name = model.get("display_name") or model.get("id") or ""
    if model_name:
        parts.append(f"{FG_BRIGHT_MAGENTA}{model_name}{R}")

    # 3. Context window
    ctx = data.get("context_window") or {}
    used_pct = ctx.get("used_percentage")
    if used_pct is not None:
        u_col = usage_color(float(used_pct))
        if cols >= 95:
            bar = make_bar(used_pct, width=10, color=u_col)
            parts.append(f"{bar} {u_col}{float(used_pct):.1f}%{R}")
        else:
            parts.append(f"{FG_WHITE}CTX{R} {u_col}{float(used_pct):.0f}%{R}")

    # 4. Cycle mode (plan / auto / accept-edits)
    cycle_mode = data.get("cycle_mode")
    if cycle_mode:
        mode_colors = {
            "plan": FG_BRIGHT_BLUE,
            "auto": FG_BRIGHT_GREEN,
            "accept-edits": FG_BRIGHT_YELLOW,
        }
        mc = mode_colors.get(cycle_mode, FG_WHITE)
        parts.append(f"{mc}[{cycle_mode}]{R}")

    # 5. Workspace folder (compact)
    ws = data.get("workspace") or {}
    cur_dir = ws.get("current_dir") or data.get("cwd") or ""
    if cur_dir and cols >= 85:
        folder = os.path.basename(cur_dir.rstrip("/")) or cur_dir
        parts.append(f"{FG_BRIGHT_BLUE}{folder}{R}")

    # 6. Running subagents / tasks
    subagents = data.get("subagents") or []
    running_sub = sum(1 for s in subagents if isinstance(s, dict) and s.get("status") == "running")
    task_count = data.get("task_count") or 0
    extras = []
    if running_sub > 0:
        extras.append(f"{FG_BRIGHT_CYAN}sub:{running_sub}{R}")
    if task_count > 0:
        extras.append(f"{FG_BRIGHT_YELLOW}bg:{task_count}{R}")
    if extras:
        parts.append(" ".join(extras))

    # 7. Estimated cost (if present)
    cost = data.get("cost") or {}
    total_usd = cost.get("total_usd")
    if total_usd is not None and float(total_usd) > 0 and cols >= 100:
        parts.append(f"{FG_WHITE}${float(total_usd):.2f}{R}")

    return SEP.join(parts)


def main():
    raw = sys.stdin.read().strip()
    if not raw:
        return
    try:
        data = json.loads(raw)
    except Exception:
        return

    cols = int(data.get("terminal_width") or 100)
    line1 = render_main_line(data, cols)
    line2 = render_quota_line(data.get("quota"), cols)
    print(line1)
    print(line2)


if __name__ == "__main__":
    main()
