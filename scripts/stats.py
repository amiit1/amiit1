"""Draw the profile's GitHub stats as SVG files, in a light and a dark version.

Also dresses the header and footer robots for today's occasion, if any
(see festive.py), and writes them next to the stats.

Runs in this repo's GitHub Action once a day, so the README never depends on a
third-party stats service. Python standard library only.

    GITHUB_TOKEN=... python scripts/stats.py <github-user> <output-dir>
"""

import datetime as dt
import json
import os
import re
import sys
import urllib.request
from html import escape

import festive

# Notebook bytes are mostly saved outputs and images, so they would drown out
# every other language. Add names here to hide them from the bar.
HIDDEN_LANGUAGES = {"Jupyter Notebook"}
TOP_LANGUAGES = 6
WIDTH = 860
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

THEMES = {
    "light": {
        "bg": "#f6f8fa", "border": "#d1d9e0", "text": "#1f2328", "muted": "#59636e", "accent": "#0969da",
        "cells": ["#eff2f5", "#b6e3ff", "#54aeff", "#0969da", "#0a3069"],
        "shell": "#ffffff", "stroke": "#1f2328", "screen": "#1f2328", "eye": "#6cb6ff",
    },
    "dark": {
        "bg": "#151b23", "border": "#3d444d", "text": "#f0f6fc", "muted": "#9198a1", "accent": "#4493f8",
        "cells": ["#212830", "#0c2d6b", "#1158c7", "#388bfd", "#9ecbff"],
        "shell": "#212830", "stroke": "#9198a1", "screen": "#0d1117", "eye": "#79c0ff",
    },
}
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
      totalCount
      nodes { languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if data.get("errors"):
        sys.exit(f"GitHub API error: {data['errors']}")
    return data["data"]["user"]


def streaks(days):
    """Current and longest run of days with at least one contribution."""
    longest = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        longest = max(longest, run)
    current = 0
    # Today is not over yet, so a quiet today does not break the streak.
    tail = days[:-1] if days and not days[-1]["contributionCount"] else days
    for day in reversed(tail):
        if not day["contributionCount"]:
            break
        current += 1
    return current, longest


def languages(repos):
    """Share of each language, where every repo counts the same.

    Weighting by raw bytes would let one repo with a large bundled file decide
    the whole bar, so each repo's languages add up to one vote.
    """
    totals, colors = {}, {}
    for repo in repos:
        edges = [e for e in repo["languages"]["edges"] if e["node"]["name"] not in HIDDEN_LANGUAGES]
        size = sum(e["size"] for e in edges)
        for edge in edges:
            name = edge["node"]["name"]
            totals[name] = totals.get(name, 0) + edge["size"] / size
            colors[name] = edge["node"]["color"] or "#8b949e"
    total = sum(totals.values()) or 1
    ranked = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    # Languages under 1% would only crowd the legend, so they join "Other".
    top = [(n, s / total, colors[n]) for n, s in ranked[:TOP_LANGUAGES] if s / total >= 0.01]
    rest = 1 - sum(share for _, share, _ in top)
    if rest >= 0.001:
        top.append(("Other", rest, "#8b949e"))
    return top


def card(height, theme, body, title, style=""):
    t = THEMES[theme]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<style>
  text {{ font-family: {SANS}; }}
  .in {{ opacity: 0; animation: in .6s ease-out forwards; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
  .grow {{ transform-box: fill-box; transform-origin: left; transform: scaleX(0); animation: grow .9s cubic-bezier(.2,.7,.2,1) .3s forwards; }}
  @keyframes grow {{ to {{ transform: scaleX(1); }} }}
  .mono {{ font-family: {MONO}; }}
{style}
  @media (prefers-reduced-motion: reduce) {{
    * {{ animation: none !important; }}
    .in, .line {{ opacity: 1; }}
    .grow, .type {{ transform: none; }}
    .scan {{ display: none; }}
  }}
</style>
<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="12" fill="{t['bg']}" stroke="{t['border']}"/>
{body}
</svg>
"""


def rolling_number(value, x, y, delay, color):
    """A number whose digits spin into place like an odometer, plus any words after it ("13 days").

    Each digit is a column of 0-9 written twice, clipped to one line and slid up to the right digit.
    The resting position is set inline, so without animation the final number simply shows.
    """
    digits_w, comma_w, space_w, line = 15.6, 7.5, 7, 32
    number, _, words = value.partition(" ")
    parts, cx = [], x
    for j, ch in enumerate(number):
        if ch.isdigit():
            column = "".join(f'<tspan x="{cx:.1f}" dy="{0 if k == 0 else line}">{k % 10}</tspan>' for k in range(20))
            stop = -(10 + int(ch)) * line
            parts.append(
                f'<text class="num roll" style="transform: translateY({stop}px); animation-delay: {delay + j * .07:.2f}s" '
                f'y="{y}" fill="{color}" font-size="26" font-weight="700">{column}</text>')
            cx += digits_w
        else:
            parts.append(f'<text class="num in" style="animation-delay: {delay:.2f}s" x="{cx:.1f}" y="{y}" fill="{color}" '
                         f'font-size="26" font-weight="700">{escape(ch)}</text>')
            cx += comma_w
    if words:
        parts.append(f'<text class="num in" style="animation-delay: {delay + .5:.2f}s" x="{cx + space_w:.1f}" y="{y}" '
                     f'fill="{color}" font-size="26" font-weight="700">{escape(words)}</text>')
    return "".join(parts)


def backdrop(theme, height, seed):
    """Today's festive effect for a card (snow, confetti...): SVG parts to put first, so it sits
    behind everything, clipped to the card's rounded corners, plus its styles. Empty on days
    without a falling effect."""
    fx = festive.dress(festive.occasion())[1]
    if fx not in festive.FALLING:
        return [], ""
    group, style = festive.effect(fx, theme, 16, WIDTH - 16, height, seed=seed)
    clip = f'<clipPath id="card"><rect x="1" y="1" width="{WIDTH - 2}" height="{height - 2}" rx="11"/></clipPath>'
    return [clip, f'<g clip-path="url(#card)">{group}</g>'], "\n" + style


# The tech stack, by group: (name, logo file in assets/icons, logo colour; None keeps the logo's own colours).
# Logos are from Simple Icons (CC0), plus Devicon (MIT) for C#, Azure and Matplotlib.
TECH = [
    ("Languages", [("C", "c", "A8B9CC"), ("C++", "cplusplus", "659AD2"), ("C#", "csharp", None),
                   ("JavaScript", "javascript", "F7DF1E"), ("TypeScript", "typescript", "3178C6"), ("Python", "python", "4B8BBE")]),
    ("Frontend", [("HTML5", "html5", "E34F26"), ("CSS", "css", "3C99DC"), ("React", "react", "61DAFB"),
                  ("Next.js", "nextdotjs", "FFFFFF"), ("Vue.js", "vuedotjs", "4FC08D"), ("Tailwind CSS", "tailwindcss", "06B6D4")]),
    ("Backend and APIs", [("Node.js", "nodedotjs", "6CC24A"), ("npm", "npm", "CB3837"), ("Express", "express", "FFFFFF"),
                          ("Django", "django", "44B78B"), ("Flask", "flask", "FFFFFF"), ("FastAPI", "fastapi", "009688")]),
    ("AI and machine learning", [("PyTorch", "pytorch", "EE4C2C"), ("TensorFlow", "tensorflow", "FF6F00"),
                                 ("NumPy", "numpy", "4DABCF"), ("pandas", "pandas", "FFFFFF"), ("Matplotlib", "matplotlib", None)]),
    ("Cloud and DevOps", [("Docker", "docker", "2496ED"), ("Nginx", "nginx", "009639"), ("Google Cloud", "googlecloud", "4285F4"),
                          ("Azure", "azure", None), ("Firebase", "firebase", "FFCA28")]),
    ("Databases", [("PostgreSQL", "postgresql", "699ECA"), ("MySQL", "mysql", "4FA3E0"), ("MongoDB", "mongodb", "47A248"),
                   ("Redis", "redis", "FF4438")]),
    ("Tools", [("Git", "git", "F05032"), ("GitHub", "github", "FFFFFF"), ("Figma", "figma", "F24E1E")]),
]


def logo(slug, color, x, y, size=14):
    """A logo from assets/icons, placed as a small nested SVG."""
    with open(os.path.join(ROOT, "assets", "icons", f"{slug}.svg"), encoding="utf-8") as f:
        svg = f.read()
    view = re.search(r'viewBox="([^"]+)"', svg).group(1)
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", svg, flags=re.S)
    inner = re.sub(r"<title>.*?</title>", "", inner, flags=re.S)
    fill = f' fill="#{color}"' if color else ""
    return f'<svg x="{x:.1f}" y="{y:.1f}" width="{size}" height="{size}" viewBox="{view}"{fill}>{inner}</svg>'


def techstack_svg(theme):
    """The tech stack: each group's chips pop in one after another, with today's festive effect behind."""
    t = THEMES[theme]
    label_x, chips_x, right, chip_h, gap, row = 28, 208, WIDTH - 28, 26, 8, 36
    parts, y, n = [], 26, 0
    chip_bg = "#24292f"
    edge = "" if theme == "light" else ' stroke="#3d444d"'
    for group, items in TECH:
        parts.append(f'<text class="in" style="animation-delay:{n * .03:.2f}s" x="{label_x}" y="{y + 17.5}" '
                     f'fill="{t["text"]}" font-size="13" font-weight="600">{escape(group)}</text>')
        x = chips_x
        for name, slug, color in items:
            w = 8 + 14 + 6 + len(name) * 6.9 + 10
            if x + w > right:  # wrap onto the next line
                x, y = chips_x, y + row
            parts.append(
                f'<g class="in" style="animation-delay:{.1 + n * .03:.2f}s">'
                f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{chip_h}" rx="6" fill="{chip_bg}"{edge}/>'
                f'{logo(slug, color, x + 8, y + 6)}'
                f'<text x="{x + 28:.1f}" y="{y + 17.5}" fill="#ffffff" font-size="12" font-weight="600">{escape(name)}</text></g>')
            x += w + gap
            n += 1
        y += row
    height = y + 10
    summary = "Tech stack. " + " ".join(f"{g}: {', '.join(i[0] for i in items)}." for g, items in TECH)
    effect, fx_style = backdrop(theme, height, seed=13)
    return card(height, theme, "\n".join(effect + parts), summary, fx_style)


def overview_svg(theme, stats, langs):
    """The stats card. The numbers roll into place while the robot waits beside them; then it
    flies down and paints the language bar with its beam, one language after another, and
    floats back up."""
    t = THEMES[theme]
    tiles = [
        (f"{stats['total']:,}", "contributions this year"),
        (f"{stats['active']}", "active days"),
        (f"{stats['current']} {'day' if stats['current'] == 1 else 'days'}", "current streak"),
    ]
    pad, tile_step = 28, 200
    parts = [f'<clipPath id="numbers"><rect x="0" y="35" width="{WIDTH}" height="28"/></clipPath>']
    for i, (value, label) in enumerate(tiles):
        x = pad + i * tile_step
        parts.append(f'<g clip-path="url(#numbers)">{rolling_number(value, x, 58, .1 + i * .12, t["text"])}</g>')
        parts.append(f'<text class="in" style="animation-delay:{.2 + i * .12:.2f}s" x="{x:.1f}" y="80" '
                     f'fill="{t["muted"]}" font-size="13">{escape(label)}</text>')

    line_w = WIDTH - 2 * pad
    parts.append(f'<line class="draw" x1="{pad}" y1="104.5" x2="{WIDTH - pad}" y2="104.5" stroke="{t["border"]}" '
                 f'stroke-dasharray="{line_w}" style="stroke-dashoffset: 0"/>')

    # Timeline, in seconds: the robot flies to the bar, paints it, then flies home.
    fly_down, fly_back = (1.2, 1.9), .8
    bar_y, bar_w, fill_time = 156, line_w, 2.2
    paint_start = fly_down[1]

    parts.append(f'<clipPath id="bar"><rect x="{pad}" y="{bar_y}" width="{bar_w}" height="10" rx="5"/></clipPath>')
    parts.append(f'<rect x="{pad}" y="{bar_y}" width="{bar_w}" height="10" rx="5" fill="{t["border"]}" opacity=".5"/>')
    parts.append('<g clip-path="url(#bar)">')
    x, clock, done_at = pad, paint_start, []
    for name, share, color in langs:
        w = share * bar_w
        dur = max(fill_time * share, .12)
        parts.append(f'<rect class="seg" style="animation-duration:{dur:.2f}s;animation-delay:{clock:.2f}s" '
                     f'x="{x:.2f}" y="{bar_y}" width="{w + 0.5:.2f}" height="10" fill="{color}"/>')
        x += w
        clock += dur
        done_at.append(clock)
    paint_end = clock
    shine = "#ffffff" if theme == "light" else "#c9d1d9"
    parts.append(f'<defs><linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="{shine}" stop-opacity="0"/>'
                 f'<stop offset=".5" stop-color="{shine}" stop-opacity=".55"/><stop offset="1" stop-color="{shine}" stop-opacity="0"/>'
                 f'</linearGradient></defs>')
    parts.append(f'<rect class="shine" style="animation-delay:{paint_end + fly_back + .3:.2f}s" x="{pad - 90}" y="{bar_y}" '
                 f'width="90" height="10" fill="url(#shine)"/>')
    parts.append("</g>")

    x = pad
    for i, (name, share, color) in enumerate(langs):
        label = f"{name} {share * 100:.1f}%"
        parts.append(
            f'<g class="in" style="animation-delay:{done_at[i] - .1:.2f}s">'
            f'<circle cx="{x + 5}" cy="192" r="5" fill="{color}"/>'
            f'<text x="{x + 16}" y="196.5" fill="{t["muted"]}" font-size="13">{escape(label)}</text></g>'
        )
        x += 16 + len(label) * 7.4 + 24

    # The robot: at home in the empty top-right corner, then over the bar while it paints.
    home, lane_y = (WIDTH - 110, 22), bar_y - 50
    # The robot hovers over the title's row as it paints, so the title appears just after it passes.
    passed_title = paint_start + (paint_end - paint_start) * (200 - pad) / bar_w
    parts.append(f'<text class="in" style="animation-delay:{passed_title:.2f}s" x="{pad}" y="130" fill="{t["text"]}" '
                 f'font-size="14" font-weight="600">Most used languages</text>')
    end = paint_end + fly_back
    pct = lambda sec: f"{sec / end * 100:.2f}%"
    look = festive.occasion()
    accessory = festive.dress(look)[0]
    beam = (f'<polygon class="paint-beam" points="-3,45 3,45 11,{bar_y - lane_y} -11,{bar_y - lane_y}" '
            f'fill="{t["accent"]}" opacity="0"/>')
    parts.append(f'<g class="painter" style="transform: translate({home[0]}px, {home[1]}px)">{beam}'
                 f'{mini_robot(t, theme, None, accessory)}</g>')

    style = f"""  .num {{ font-variant-numeric: tabular-nums; }}
  .roll {{ animation: roll 1.5s cubic-bezier(.15,.8,.25,1) both; }}
  @keyframes roll {{ from {{ transform: translateY(0); }} }}
  .draw {{ animation: draw 1s ease-out .4s both; }}
  @keyframes draw {{ from {{ stroke-dashoffset: {line_w}; }} }}
  .seg {{ transform-box: fill-box; transform-origin: left; animation-name: seg; animation-timing-function: linear; animation-fill-mode: both; }}
  @keyframes seg {{ from {{ transform: scaleX(0); }} }}
  .shine {{ animation: shine 6s ease-in-out infinite; }}
  @keyframes shine {{ 0% {{ transform: translateX(0); }} 25%, 100% {{ transform: translateX({bar_w + 90}px); }} }}
  .painter {{ animation: painter {end:.2f}s both; }}
  @keyframes painter {{
    0%, {pct(fly_down[0])} {{ transform: translate({home[0]}px, {home[1]}px); animation-timing-function: ease-in-out; }}
    {pct(paint_start)} {{ transform: translate({pad}px, {lane_y}px); animation-timing-function: linear; }}
    {pct(paint_end)} {{ transform: translate({pad + bar_w}px, {lane_y}px); animation-timing-function: ease-in-out; }}
    100% {{ transform: translate({home[0]}px, {home[1]}px); }}
  }}
  .paint-beam {{ animation: paint-beam {end:.2f}s both; }}
  @keyframes paint-beam {{ 0%, {pct(paint_start - .05)} {{ opacity: 0; }} {pct(paint_start)}, {pct(paint_end)} {{ opacity: .35; }} {pct(paint_end + .15)}, 100% {{ opacity: 0; }} }}
  .bob {{ animation: bob 1.6s ease-in-out infinite; }}
  @keyframes bob {{ 50% {{ transform: translateY(-3px); }} }}
  .led {{ animation: led 1.2s ease-in-out infinite; }}
  @keyframes led {{ 50% {{ opacity: .3; }} }}
  .eye {{ transform-box: fill-box; transform-origin: center; animation: blink 3.5s infinite; }}
  @keyframes blink {{ 0%, 90%, 96%, 100% {{ transform: scaleY(1); }} 93% {{ transform: scaleY(.1); }} }}"""
    effect, fx_style = backdrop(theme, 222, seed=5)
    return card(222, theme, "\n".join(effect + parts), "GitHub stats and most used languages", style + fx_style)


def mini_robot(t, theme, beam_to, accessory=None):
    """A small version of the header's robot, centred on x=0, with a scanning beam below it.

    beam_to is where the beam ends (None: no beam). accessory is a festive.LOOKS accessory
    name, or None for the plain robot.
    """
    extra, hide = festive.mini_accessory(accessory, theme)
    stalk = f'<line x1="0" y1="10" x2="0" y2="5" stroke="{t["stroke"]}" stroke-width="1.75" stroke-linecap="round"/>'
    light = f'<circle class="led" cx="0" cy="3.5" r="2.5" fill="{t["accent"]}"/>'
    antenna = {"antenna": "", "light": stalk}.get(hide, stalk + light)
    beam = "" if beam_to is None else f"""<defs><linearGradient id="beam" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="{t['accent']}" stop-opacity=".45"/>
  <stop offset="1" stop-color="{t['accent']}" stop-opacity=".04"/>
</linearGradient></defs>
<polygon points="-3,45 3,45 13,{beam_to} -13,{beam_to}" fill="url(#beam)"/>"""
    return f"""{beam}
<g class="bob">
  {antenna}
  <rect x="-14" y="10" width="28" height="21" rx="7.5" fill="{t['shell']}" stroke="{t['stroke']}" stroke-width="1.75"/>
  <rect x="-10" y="14" width="20" height="13" rx="4" fill="{t['screen']}"/>
  <circle class="eye" cx="-4.5" cy="20.5" r="2" fill="{t['eye']}"/>
  <circle class="eye" cx="4.5" cy="20.5" r="2" fill="{t['eye']}"/>
  <rect x="-9" y="32" width="18" height="12" rx="5" fill="{t['shell']}" stroke="{t['stroke']}" stroke-width="1.75"/>
  <circle cx="0" cy="44" r="2.5" fill="{t['accent']}"/>
  {extra}
</g>"""


def calendar_svg(theme, weeks, total):
    """The contribution calendar, lit up week by week as a little robot scans across it."""
    t = THEMES[theme]
    cell, step = 11.5, 14.5
    left, top = 62, 84
    delay, sweep, cycle = 0.4, 6.0, 8.0  # the robot crosses the grid in `sweep` seconds
    x0 = left + cell / 2
    x1 = left + (len(weeks) - 1) * step + cell / 2
    grid_bottom = top + 7 * step

    look = festive.occasion()
    accessory = festive.dress(look)[0]
    parts = []
    for label, row in (("Mon", 1), ("Wed", 3), ("Fri", 5)):
        parts.append(f'<text x="28" y="{top + row * step + 9.5:g}" fill="{t["muted"]}" font-size="11">{label}</text>')

    last_month = None
    for col, week in enumerate(weeks):
        x = left + col * step
        first = dt.date.fromisoformat(week["contributionDays"][0]["date"])
        if first.month != last_month and col < len(weeks) - 2:
            if last_month is not None or first.day <= 7:
                parts.append(f'<text x="{x:g}" y="{top - 9}" fill="{t["muted"]}" font-size="11">{first.strftime("%b")}</text>')
            last_month = first.month
        # When the robot's beam reaches this column.
        lit_at = delay + sweep * col / max(len(weeks) - 1, 1)
        for day in week["contributionDays"]:
            row = (dt.date.fromisoformat(day["date"]).weekday() + 1) % 7  # Sunday on top, like GitHub
            level = LEVELS.index(day["contributionLevel"])
            lit = f' class="lit" style="animation-delay:{lit_at:.2f}s"' if level else ""
            parts.append(
                f'<rect{lit} x="{x:g}" y="{top + row * step:g}" width="{cell}" height="{cell}" rx="2.5" fill="{t["cells"][level]}"/>'
            )

    # The robot hovers 18px below the card's top edge (room for a hat); its beam reaches the grid's bottom row.
    parts.append(f'<g class="scan"><g transform="translate(0 18)">{mini_robot(t, theme, grid_bottom - 20, accessory)}</g></g>')

    # Total on the left, "Less ... More" legend on the right, like GitHub.
    y = grid_bottom + 12
    parts.append(
        f'<text class="in" x="28" y="{y + 10:g}" fill="{t["text"]}" font-size="13" font-weight="600">'
        f'{total:,} contributions in the last year</text>'
    )
    x = left + 47 * step + cell - 32  # so "More" ends where the grid ends
    parts.append(f'<text x="{x - 8:g}" y="{y + 9.5:g}" fill="{t["muted"]}" font-size="11" text-anchor="end">Less</text>')
    for i, color in enumerate(t["cells"]):
        parts.append(f'<rect x="{x + i * step:g}" y="{y:g}" width="{cell}" height="{cell}" rx="2.5" fill="{color}"/>')
    parts.append(f'<text x="{x + 5 * step + 4:g}" y="{y + 9.5:g}" fill="{t["muted"]}" font-size="11">More</text>')

    end = sweep / cycle * 100
    style = f"""  .lit {{ animation: lit .5s ease-out both; }}
  @keyframes lit {{ from {{ fill: {t['cells'][0]}; }} 40% {{ fill: {t['eye']}; }} }}
  .scan {{ opacity: 0; animation: scan {cycle}s linear {delay}s infinite; }}
  @keyframes scan {{
    0% {{ transform: translateX({x0:g}px); opacity: 0; }}
    4% {{ opacity: 1; }}
    {end:g}% {{ transform: translateX({x1:g}px); opacity: 1; }}
    {end + 6:g}%, 100% {{ transform: translateX({x1:g}px); opacity: 0; }}
  }}
  .bob {{ animation: bob 1.6s ease-in-out infinite; }}
  @keyframes bob {{ 50% {{ transform: translateY(-3px); }} }}
  .led {{ animation: led 1.2s ease-in-out infinite; }}
  @keyframes led {{ 50% {{ opacity: .3; }} }}
  .eye {{ transform-box: fill-box; transform-origin: center; animation: blink 3.5s infinite; }}
  @keyframes blink {{ 0%, 90%, 96%, 100% {{ transform: scaleY(1); }} 93% {{ transform: scaleY(.1); }} }}"""
    height = round(y + 32)
    effect, fx_style = backdrop(theme, height, seed=3)
    if effect:
        # A solid block behind the squares hides each falling piece completely while it passes
        # the grid, instead of letting bits show in the gaps.
        grid_w = (len(weeks) - 1) * step + cell
        backing = f'<rect x="{left - 2:g}" y="{top - 2:g}" width="{grid_w + 4:g}" height="{6 * step + cell + 4:g}" rx="3" fill="{t["bg"]}"/>'
        parts[:0] = effect + [backing]
        style += fx_style
    return card(height, theme, "\n".join(parts), f"{total:,} contributions in the last year", style)


def terminal_svg(theme):
    """A terminal window that types out a short introduction."""
    t = THEMES[theme]
    lines = [
        ("cmd", "whoami"),
        ("out", "Amit Gupta, developer and lifelong learner"),
        ("cmd", "cat now.txt"),
        ("row", "working on", "AI and IoT projects"),
        ("row", "learning", "advanced ML and edge computing"),
        ("row", "ask me about", "anything tech"),
        ("end",),
    ]
    char_w, x, y0, gap = 8.6, 28, 74, 23
    parts = [
        f'<circle cx="26" cy="22" r="5.5" fill="#ff5f57"/><circle cx="44" cy="22" r="5.5" fill="#febc2e"/>'
        f'<circle cx="62" cy="22" r="5.5" fill="#28c840"/>',
        f'<text class="mono" x="{WIDTH / 2:g}" y="26" fill="{t["muted"]}" font-size="12" text-anchor="middle">amit@github: ~</text>',
        f'<line x1="1" y1="43.5" x2="{WIDTH - 1}" y2="43.5" stroke="{t["border"]}"/>',
    ]
    clock = 0.4
    for i, (kind, *text) in enumerate(lines):
        y = y0 + i * gap
        show = f'style="animation-delay:{clock:.2f}s"'
        if kind in ("cmd", "end"):
            prompt = f'<text class="mono" x="{x}" y="{y}" fill="{t["accent"]}" font-size="14" font-weight="700">$</text>'
            if kind == "end":
                parts.append(
                    f'<g class="line" {show}>{prompt}<rect class="cursor" x="{x + 18}" y="{y - 13}" width="8.5" height="16" fill="{t["accent"]}"/></g>'
                )
                break
            cmd = text[0]
            typing = len(cmd) * 0.07
            parts.append(
                f'<clipPath id="type{i}"><rect class="type" x="{x + 17}" y="{y - 16}" width="{len(cmd) * char_w + 6:g}" height="22" '
                f'style="animation: type {typing:.2f}s steps({len(cmd)}) {clock + 0.25:.2f}s both"/></clipPath>'
                f'<g class="line" {show}>{prompt}<text class="mono" x="{x + 18}" y="{y}" fill="{t["text"]}" font-size="14" '
                f'clip-path="url(#type{i})">{escape(cmd)}</text></g>'
            )
            clock += 0.25 + typing + 0.35
        else:
            if kind == "out":
                body = f'<text class="mono" x="{x}" y="{y}" fill="{t["muted"]}" font-size="14">{escape(text[0])}</text>'
            else:
                body = (
                    f'<text class="mono" x="{x}" y="{y}" fill="{t["muted"]}" font-size="14">{escape(text[0])}</text>'
                    f'<text class="mono" x="{x + 140}" y="{y}" fill="{t["text"]}" font-size="14">{escape(text[1])}</text>'
                )
            parts.append(f'<g class="line" {show}>{body}</g>')
            clock += 0.12
            if i + 1 < len(lines) and lines[i + 1][0] != "row" and lines[i + 1][0] != "out":
                clock += 0.45

    style = """  .line { opacity: 0; animation: show .01s linear both; }
  @keyframes show { to { opacity: 1; } }
  .type { transform-box: fill-box; transform-origin: left; }
  @keyframes type { from { transform: scaleX(0); } to { transform: scaleX(1); } }
  .cursor { animation: cursor 1s steps(1) infinite; }
  @keyframes cursor { 50% { opacity: 0; } }"""
    height = y0 + (len(lines) - 1) * gap + 26
    effect, fx_style = backdrop(theme, height, seed=9)
    parts[:0] = effect
    style += fx_style
    summary = (
        "Terminal: Amit Gupta, developer and lifelong learner. Working on AI and IoT projects, learning advanced ML "
        "and edge computing, ask me about anything tech."
    )
    return card(height, theme, "\n".join(parts), summary, style)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    login, out = sys.argv[1], sys.argv[2]
    token = os.environ.get("GITHUB_TOKEN") or sys.exit("Set GITHUB_TOKEN.")
    user = fetch(login, token)

    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = calendar["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    current, longest = streaks(days)
    stats = {
        "total": calendar["totalContributions"],
        "active": sum(1 for d in days if d["contributionCount"]),
        "current": current,
        "longest": longest,
        "repos": user["repositories"]["totalCount"],
    }
    langs = languages(user["repositories"]["nodes"])

    os.makedirs(out, exist_ok=True)
    for theme in THEMES:
        files = {
            f"overview-{theme}.svg": overview_svg(theme, stats, langs),
            f"calendar-{theme}.svg": calendar_svg(theme, weeks, calendar["totalContributions"]),
            f"terminal-{theme}.svg": terminal_svg(theme),
            f"techstack-{theme}.svg": techstack_svg(theme),
        }
        for name, svg in files.items():
            with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                f.write(svg)

    # The README shows the header and footer from the output branch, so they change with the occasion.
    look = festive.occasion()
    for name in ("header", "footer"):
        for theme in THEMES:
            with open(os.path.join(ROOT, "assets", f"{name}-{theme}.svg"), encoding="utf-8") as f:
                svg = festive.decorate(f.read(), name, theme, look)
            with open(os.path.join(out, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg)
    print(f"Wrote stats for {login} to {out}: {stats}; occasion: {look or 'none'}")

    # From December on, check next year's dates, so there is time to add them before Holi.
    day = festive.today()
    year = day.year + (1 if day.month == 12 else 0)
    missing = festive.missing_festivals(year)
    if missing:
        # Shows as a warning on the Action's run page.
        print(f"::warning::No {year} dates yet for {', '.join(missing)}. Add them to DATED in scripts/festive.py.")


if __name__ == "__main__":
    main()
