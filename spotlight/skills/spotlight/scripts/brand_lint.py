#!/usr/bin/env python3
"""
Spare brand pre-flight linter for HTML deliverables.

Usage:
    python3 brand_lint.py file.html [file2.html ...]

Checks the §15 brand checklist heuristically and prints ERRORs (must fix) and
WARNs (review). Exit code is non-zero if any ERROR is found.

Circle policy: the brand bans *decorative* circles (they export as black blobs),
but Lucide-style stroke icons legitimately use <circle> (clocks, users, targets).
A <circle> is therefore ALLOWED when it sits inside an icon-context <svg> — one
whose opening tag carries `viewBox="0 0 24 24"` or `stroke="currentColor"` (the
markers the recipe mandates for icons) — or when an explicit
`<!-- lint-allow-circle -->` pragma comment appears shortly before it. Any other
(bare, decorative) <circle> is still an ERROR.

Brand hex inside `--var: #hex` token definitions (the theme) is allowed anywhere,
including inside inlined <style> blocks; hex in comments is ignored. Any other
hardcoded brand hex is an ERROR.
"""
import sys
import re

BRAND_HEX = {
    "#5d1b69": "Spare Purple",
    "#ffc01f": "Spare Yellow",
    "#ffa070": "Spare Coral",
    "#2d7dd2": "Spare Blue",
}

# Emoji-ish ranges (skip plain text punctuation; this targets pictographs).
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F0FF✀-➿☀-⛿]"
)

# Markers that identify an <svg> opening tag as an icon context (see the recipe:
# icons are `viewBox="0 0 24 24" fill="none" stroke="currentColor"`).
ICON_SVG_MARKER_RE = re.compile(
    r"viewbox\s*=\s*['\"]0 0 24 24['\"]|stroke\s*=\s*['\"]currentcolor['\"]"
)

CIRCLE_PRAGMA = "<!-- lint-allow-circle -->"
# How far back (in characters) the pragma may appear before the <circle>.
CIRCLE_PRAGMA_WINDOW = 300


def circle_is_allowed(low, circle_pos):
    """Return True if the <circle> at circle_pos is in a permitted context:
    inside an icon-marked <svg>, or preceded by the lint-allow-circle pragma."""
    # Pragma escape hatch: comment within the preceding window.
    window_start = max(0, circle_pos - CIRCLE_PRAGMA_WINDOW)
    if CIRCLE_PRAGMA in low[window_start:circle_pos]:
        return True
    # Icon context: enclosing <svg ...> opening tag carries an icon marker,
    # and that svg hasn't been closed before the circle.
    svg_open = low.rfind("<svg", 0, circle_pos)
    if svg_open == -1:
        return False
    if low.find("</svg>", svg_open, circle_pos) != -1:
        return False  # that svg closed already — circle isn't inside it
    tag_end = low.find(">", svg_open, circle_pos)
    open_tag = low[svg_open:tag_end] if tag_end != -1 else low[svg_open:circle_pos]
    return bool(ICON_SVG_MARKER_RE.search(open_tag))


def lint(path):
    errors, warns = [], []
    with open(path, "r", encoding="utf-8") as f:
        html = f.read()
    low = html.lower()
    # Comment-stripped copy (CSS /* */ and HTML <!-- -->) for checks that should
    # ignore documentation/notes — e.g. hex values cited in comments.
    nocom = re.sub(r"/\*.*?\*/", "", low, flags=re.S)
    nocom = re.sub(r"<!--.*?-->", "", nocom, flags=re.S)

    # 1. Hardcoded brand hex (allowed only in a `--var: #hex` token definition;
    #    hex inside comments is ignored)
    for hexval, name in BRAND_HEX.items():
        for m in re.finditer(re.escape(hexval), nocom):
            line_start = nocom.rfind("\n", 0, m.start()) + 1
            line_end = nocom.find("\n", m.start())
            line = nocom[line_start:] if line_end == -1 else nocom[line_start:line_end]
            if re.search(r"--[\w-]+\s*:\s*" + re.escape(hexval), line):
                continue  # token definition — fine
            errors.append(f"Hardcoded {name} ({hexval}) — use a CSS variable instead.")
            break

    # 2. Monospace on numbers/stats
    if re.search(r"font-family\s*:\s*[^;]*mono", low) and re.search(r"stat-(num|lg|xl)", low):
        warns.append("Monospace font-family near stat classes — numbers must use Bricolage Grotesque.")

    # 3. Emoji
    if EMOJI_RE.search(html):
        found = "".join(sorted(set(EMOJI_RE.findall(html))))[:10]
        errors.append(f"Emoji found ({found}) — use inline SVG icons instead.")

    # 4. Forbidden decorative elements
    #    <circle> inside icon-context SVGs (or behind the lint-allow-circle
    #    pragma) is fine; bare decorative circles still hard-fail. See docstring.
    bad_circles = sum(
        1 for m in re.finditer(r"<circle\b", low) if not circle_is_allowed(low, m.start())
    )
    if bad_circles:
        errors.append(
            f"{bad_circles} decorative SVG <circle> outside an icon context — exports as a "
            "black blob. Remove, move into a Lucide-style icon svg "
            "(viewBox=\"0 0 24 24\" stroke=\"currentColor\"), or precede with "
            "<!-- lint-allow-circle --> if intentional.")
    if re.search(r"border-radius\s*:\s*50%", low):
        warns.append("border-radius:50% — check it isn't a decorative circle/orbit.")
    if "radial-gradient" in low and "kpi" not in low:
        warns.append("radial-gradient outside KPI tiles — avoid decorative blobs.")
    # Flag glassmorphism/neon blur only when applied inline (the bundled theme's
    # single .glow rule in a <style> block is allowed and shouldn't trip this).
    if re.search(r'style\s*=\s*"[^"]*(?:backdrop-filter|filter\s*:\s*blur)', low):
        warns.append("Inline blur/backdrop-filter — glassmorphism/neon effects export as black blobs.")

    # 5. Raw image tags
    for m in re.finditer(r"<img\b[^>]*src\s*=\s*['\"]([^'\"]*)", low):
        warns.append("Raw <img src> — use a placeholder for images to be filled.")
        break

    # 6. Grid of tinted panels (cheap-infographic signal)
    tinted = len(re.findall(r"\bpnl\s+(ac|wm|co|in|su|al)\b", low))
    if tinted > 1:
        # crude: more than one tinted panel anywhere is worth a look; >2 likely a grid
        (errors if tinted > 2 else warns).append(
            f"{tinted} tinted panels (.pnl.ac/.wm/...) — max ONE per layout section. "
            "Keep cards white; color the icon tiles instead.")

    # 7. Bullet walls
    li = low.count("<li")
    if li > 5 and "<ul" in low:
        warns.append(f"{li} <li> items — walls of bullets (>5) should become cards or numbered rows.")

    # 8. flex:1 on a card
    if re.search(r"class\s*=\s*['\"][^'\"]*\bpnl\b[^'\"]*['\"][^>]*flex\s*:\s*1", low):
        warns.append("flex:1 on a .pnl card creates empty boxes — put flex:1 on the group wrapper only.")

    return errors, warns


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    total_errors = 0
    for path in sys.argv[1:]:
        errors, warns = lint(path)
        total_errors += len(errors)
        print(f"\n=== {path} ===")
        if not errors and not warns:
            print("✓ Clean — no brand issues found.")
        for e in errors:
            print(f"  ERROR  {e}")
        for w in warns:
            print(f"  WARN   {w}")
    print()
    sys.exit(1 if total_errors else 0)


if __name__ == "__main__":
    main()
