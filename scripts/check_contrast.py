#!/usr/bin/env python3
"""Verify WCAG contrast for the design tokens in both light and dark themes."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKENS = ROOT / "packages" / "design" / "src" / "tokens.css"

TEXT_PAIRS = [
    ("ink", "canvas"),
    ("ink", "surface"),
    ("ink", "surface-raised"),
    ("ink", "sunken"),
    ("ink-muted", "canvas"),
    ("ink-muted", "surface"),
    ("ink-muted", "surface-raised"),
    ("ink-muted", "sunken"),
    ("primary", "surface"),
    ("primary", "canvas"),
    ("primary", "sunken"),
    ("primary", "primary-soft"),
    ("primary-ink", "primary"),
    ("primary-ink", "primary-hover"),
    ("accent-ink", "accent"),
    ("success", "surface"),
    ("success", "success-soft"),
    ("danger", "surface"),
    ("danger", "danger-soft"),
    ("danger-ink", "danger"),
    ("info", "surface"),
    ("info", "info-soft"),
]
UI_PAIRS = [
    ("primary", "surface"),
    ("primary", "canvas"),
    ("ink-muted", "surface"),
    ("line-strong", "surface"),
]


def parse_blocks(css: str):
    def block(selector: str):
        match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css, re.S)
        if not match:
            raise SystemExit(f"Missing block {selector}")
        return dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6})", match.group(1)))

    return {"light": block(":root"), "dark": block(".dark")}


def luminance(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    rgb = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ratio(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def main() -> int:
    themes = parse_blocks(TOKENS.read_text(encoding="utf-8"))
    failures = []
    print(f"{'theme':>5} {'pair':<34} {'ratio':>6} {'min':>4}  result")
    for theme_name, tokens in themes.items():
        for fg, bg in TEXT_PAIRS:
            value = ratio(tokens[fg], tokens[bg])
            ok = value >= 4.5
            print(f"{theme_name:>5} {fg + ' on ' + bg:<34} {value:6.2f} {4.5:>4}  {'PASS' if ok else 'FAIL'}")
            if not ok:
                failures.append((theme_name, fg, bg, value, 4.5))
        for fg, bg in UI_PAIRS:
            minimum = 3.0 if bg != "surface" or fg != "line-strong" else 1.0
            value = ratio(tokens[fg], tokens[bg])
            ok = value >= minimum
            print(f"{theme_name:>5} {fg + ' on ' + bg:<34} {value:6.2f} {minimum:>4}  {'PASS' if ok else 'FAIL'}")
            if not ok:
                failures.append((theme_name, fg, bg, value, minimum))
    if failures:
        print("\nContrast failures:")
        for theme_name, fg, bg, value, minimum in failures:
            print(f"  [{theme_name}] {fg} on {bg}: {value:.2f} < {minimum}")
        return 1
    print("\nAll contrast checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
