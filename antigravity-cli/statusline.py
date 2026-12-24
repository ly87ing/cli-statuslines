#!/usr/bin/env python3
"""Two-line status for Antigravity CLI. No optional packages or session files."""

from datetime import datetime, timezone
import json
import math
import os
import re
import sys
import unicodedata


DUMB = os.environ.get("TERM") == "dumb"
ASCII = DUMB or os.environ.get("STATUSLINE_ASCII") == "1"
COLOR = not DUMB and not os.environ.get("NO_COLOR")
ANSI = re.compile(r"\033\[[0-9;]*m")


def style(text, code, bold=False):
    if not COLOR:
        return text
    weight = "\033[1m" if bold else ""
    return f"\033[{code}m{weight}{text}\033[0m"


SEP = style(" | " if ASCII else " │ ", 37)


def clean(value):
    if not isinstance(value, str):
        return ""
    # Keep a payload or a directory name from adding extra rows or terminal codes.
    value = "".join(c for c in value if unicodedata.category(c) not in {"Cc", "Cf", "Cs", "Zl", "Zp"})
    return value.encode("ascii", "replace").decode("ascii") if ASCII else value


def width(text):
    # Count wide glyphs twice and conservatively charge one cell for combining marks.
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1
               for c in ANSI.sub("", text))


def obj(value):
    return value if isinstance(value, dict) else {}


def number(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        result = float(value)
    except (ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def columns(*values):
    for value in values:
        if (isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 99999):
            return value
        if isinstance(value, str) and re.fullmatch(r"[0-9]{1,5}", value) and int(value):
            return int(value)
    return 100


def duration(info):
    seconds = number(info.get("reset_in_seconds"))
    if seconds is None:
        stamp = info.get("reset_time")
        if not isinstance(stamp, str):
            return ""
        try:
            reset = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if reset.tzinfo is None:
                return ""
            seconds = (reset - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, OverflowError):
            return ""
    if seconds <= 0:
        return "now"
    days, rest = divmod(int(seconds), 86400)
    hours, rest = divmod(rest, 3600)
    mins, secs = divmod(rest, 60)
    if days:
        return f"{days}d" + (f"{hours}h" if hours else "")
    if hours:
        return f"{hours}h" + (f"{mins}m" if mins else "")
    return f"{mins}m" if mins else f"{secs}s"


def make_bar(pct):
    units = int(pct * 0.4)
    full, part = divmod(units, 4)
    partial = "." if ASCII else "·░▒▓"[part]
    bar = ("#" if ASCII else "█") * full
    return (bar + partial)[:10].ljust(10, "." if ASCII else "·")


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
        hint = "syncing... (run /usage to refresh)"
        for text in (hint, "syncing...", "--"):
            line = style("Quota:", 36) + " " + style(text, 37)
            if width(line) <= cols:
                return line
        return ""
    items = sorted(((key, info) for key, info in quota.items()
                    if isinstance(info, dict) and not info.get("disabled")), key=bucket_sort_key)
    if not items:
        return style("Quota:", 36) + " " + style("none", 37) if cols >= 11 else ""

    ids = [key for key, _ in items]
    buckets = []
    for key, info in items:
        label = clean(format_bucket_label(key, ids)) or "?"
        fraction = number(info.get("remaining_fraction"))
        amount = info.get("remaining_amount")
        if fraction is not None:
            pct = max(0, min(100, fraction * 100))
            val = style(f"{pct:.0f}%", 91 if pct <= 15 else 93 if pct <= 40 else 92, True)
        elif isinstance(amount, str) and clean(amount):
            val = style(clean(amount), 96, True)
        elif number(amount) is not None:
            val = style(str(amount), 96, True)
        else:
            val = style("--", 37)
        reset = duration(info)
        timer = ""
        if reset:
            timer = " " + style(f"({reset})" if ASCII or cols < 90 else "↻" + reset, 36)
        buckets.append((style(label, 97), val, timer))

    prefix = style("Quota", 36) + " "
    # Show all balances before dropping any bucket. Never truncate a percentage.
    for with_time, sep, head in [(True, SEP, prefix), (False, SEP, prefix), (False, " ", "")]:
        parts = [label + " " + value + (timer if with_time else "")
                 for label, value, timer in buckets]
        line = head + sep.join(parts)
        if width(line) <= cols:
            return line
    visible = []
    for part in parts:
        candidate = visible + [part]
        more = len(parts) - len(candidate)
        if width(" ".join(candidate) + f" +{more}") <= cols:
            visible = candidate
    if visible:
        return " ".join(visible) + f" +{len(parts) - len(visible)}"
    if len(parts) == 1:
        value = buckets[0][1]
        if width(value) <= cols:
            return value
    remaining = f"+{len(parts)}"
    return remaining if len(remaining) <= cols else ""


def render_main_line(data, cols):
    states = {
        "idle": ("●", "READY", 92), "working": ("⚙", "WORK", 96),
        "tool_use": ("⚡", "TOOL", 95), "reviewing": ("◈", "REVIEW", 93),
        "error": ("✖", "ERR", 91), "initializing": ("◌", "INIT", 90),
        "authenticating": ("🔑", "AUTH", 93),
    }
    state = clean(data.get("agent_state")) or "idle"
    icon, label, code = states.get(state, ("●", state.upper(), 37))
    status = style(label if ASCII else f"{icon} {label}", code, True)
    model = obj(data.get("model"))
    name = clean(model.get("display_name")) or clean(model.get("id"))
    mode = clean(data.get("cycle_mode"))
    directory = clean(obj(data.get("workspace")).get("current_dir")) or clean(data.get("cwd"))
    folder = directory.replace("\\", "/").rstrip("/").split("/")[-1]
    agents = data.get("subagents")
    running = sum(obj(s).get("status") == "running" for s in agents) if isinstance(agents, list) else 0
    tasks = int(number(data.get("task_count")) or 0)
    cost = number(obj(data.get("cost")).get("total_usd")) or 0
    ctx = number(obj(data.get("context_window")).get("used_percentage"))
    context = small = tiny = ""
    if ctx is not None and 0 <= ctx <= 100:
        ctx_color = 91 if ctx >= 85 else 93 if ctx >= 60 else 96
        tiny = style(f"{ctx:.0f}%", ctx_color)
        small = style("CTX", 37) + " " + tiny
        context = (style(make_bar(ctx), ctx_color) + " " + style(f"{ctx:.1f}%", ctx_color)
                   if cols >= 95 else small)

    # Preserve state and context while shedding less important complete fields.
    extras = []
    if running:
        extras.append(style(f"sub:{running}", 96))
    if tasks > 0:
        extras.append(style(f"bg:{tasks}", 93))
    fields = {
        "state": status,
        "model": style(name, 95) if name else "",
        "ctx": context,
        "mode": style(f"[{mode}]", {"plan": 94, "auto": 92, "accept-edits": 93}.get(mode, 37)) if mode else "",
        "dir": style(folder, 94) if folder and cols >= 85 else "",
        "tasks": " ".join(extras),
        "cost": style(f"${cost:.2f}", 37) if cost > 0 and cols >= 100 else "",
    }
    for key in ("", "cost", "dir", "ctx", "mode", "tasks", "model"):
        if key:
            fields[key] = small if key == "ctx" else ""
        line = SEP.join(part for part in fields.values() if part)
        if width(line) <= cols:
            return line
    for line in (" ".join(filter(None, (style(label, code, True), small))), small, tiny, label):
        if line and width(line) <= cols:
            return line
    return ""


def main():
    try:
        data = json.loads(sys.stdin.buffer.read())
    except (ValueError, RecursionError):
        return
    if not isinstance(data, dict):
        return
    cols = columns(os.environ.get("STATUSLINE_WIDTH"), data.get("terminal_width"),
                   os.environ.get("COLUMNS"))
    lines = [render_main_line(data, cols), render_quota_line(data.get("quota"), cols)]
    output = "".join(line + "\n" for line in lines if line)
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    main()
