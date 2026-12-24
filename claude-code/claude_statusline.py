#!/usr/bin/env python3
"""Portable Claude Code status line. Only the snapshot, environment and clock are used."""

import json
import math
import os
import re
import sys
import time
import unicodedata


def obj(value):
    return value if isinstance(value, dict) else {}


def number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if 0 <= value < 10**12 and math.isfinite(value):
            return value
    return None


def clean(value, ascii_only):
    if not isinstance(value, str) or re.search(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]", value):
        return ""
    if ascii_only:
        return value.encode("ascii", "replace").decode("ascii")
    return "".join(c for c in value if unicodedata.category(c) != "Cs")


def width(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def columns(name):
    value = os.environ.get(name, "")
    return int(value) if re.fullmatch(r"[0-9]{1,5}", value) else 0


def countdown(reset, now):
    if number(reset) is None:
        return ""
    left = max(0, int(reset) - now)
    if left >= 86400:
        return f"{left // 86400}d {left % 86400 // 3600}h"
    if left >= 3600:
        return f"{left // 3600}h {left % 3600 // 60}m"
    return f"{left // 60}m"


def render(data):
    limit = columns("STATUSLINE_WIDTH") or (columns("COLUMNS") or 124) - 4
    dumb = os.environ.get("TERM") == "dumb"
    ascii_only = dumb or os.environ.get("STATUSLINE_ASCII") == "1"
    color = not dumb and not os.environ.get("NO_COLOR")
    arrow = "->" if ascii_only else "→"
    model = obj(data.get("model"))
    name = clean(model.get("display_name"), ascii_only) or clean(model.get("id"), ascii_only)
    effort = clean(obj(data.get("effort")).get("level"), ascii_only)
    limits = obj(data.get("rate_limits"))
    fields = [
        ("Ctx", "C", "255;255;255", obj(data.get("context_window"))),
        ("5h", "5h:", "135;255;95", obj(limits.get("five_hour"))),
        ("Wk", "W:", "175;135;255", obj(limits.get("seven_day"))),
    ]
    now = int(time.time())
    for level in range(4):
        parts = []
        if name and level < 2:
            suffix = f" ({effort})" if effort and level == 0 else ""
            parts.append(("95;215;255", name + suffix))
        for label, short, rgb, item in fields:
            used = number(item.get("used_percentage"))
            if used is None or used > 100:
                continue
            value = f"{used:.0f}%"
            reset = countdown(item.get("resets_at"), now) if label != "Ctx" else ""
            if level == 0:
                text = f"{label}: {value}" + (f" {arrow} {reset}" if reset else "")
            else:
                text = short + value
                if reset and level < 3:
                    text += "(" + reset.replace(" ", "") + ")"
            if level == 3 and sum(len(s) + 1 for _, s in parts) + len(text) > limit:
                continue
            parts.append((rgb, text))
        sep = " " if level else " | "
        plain = sep.join(text for _, text in parts)
        if plain and width(plain) <= limit:
            if not color:
                return plain
            return ("\033[0;38;2;188;188;188m" + sep).join(
                f"\033[1;38;2;{rgb}m{text}\033[0m" for rgb, text in parts
            )
    return name if width(name) <= limit else ""


def main():
    try:
        snapshot = json.loads(sys.stdin.buffer.read())
    except (ValueError, RecursionError):
        return
    sys.stdout.buffer.write(render(obj(snapshot)).encode("utf-8"))


if __name__ == "__main__":
    main()
