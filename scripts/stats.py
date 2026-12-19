"""Draw the profile's GitHub stats as SVG files, in a light and a dark version.

Runs in this repo's GitHub Action once a day, so the README never depends on a
third-party stats service. Python standard library only.

    GITHUB_TOKEN=... python scripts/stats.py <github-user> <output-dir>
"""

import datetime as dt
import json
import os
import random
import sys
import urllib.request
from html import escape

# Notebook bytes are mostly saved outputs and images, so they would drown out
# every other language. Add names here to hide them from the bar.
HIDDEN_LANGUAGES = {"Jupyter Notebook"}
TOP_LANGUAGES = 6
WIDTH = 860

THEMES = {
    "light": {
        "bg": "#f6f8fa", "border": "#d1d9e0", "text": "#1f2328", "muted": "#59636e", "accent": "#0969da",
        "cells": ["#eff2f5", "#b6e3ff", "#54aeff", "#0969da", "#0a3069"],
        "shell": "#ffffff", "stroke": "#1f2328", "screen": "#1f2328", "eye": "#6cb6ff",
        "hat": "#cf222e", "fur": "#ffffff", "snow": "#6aaee8",
    },
    "dark": {
        "bg": "#151b23", "border": "#3d444d", "text": "#f0f6fc", "muted": "#9198a1", "accent": "#4493f8",
        "cells": ["#212830", "#0c2d6b", "#1158c7", "#388bfd", "#9ecbff"],
        "shell": "#212830", "stroke": "#9198a1", "screen": "#0d1117", "eye": "#79c0ff",
        "hat": "#da3633", "fur": "#e6edf3", "snow": "#e6edf3",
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


def overview_svg(theme, stats, langs):
    t = THEMES[theme]
    tiles = [
        (f"{stats['total']:,}", "contributions this year"),
        (f"{stats['active']}", "active days"),
        (f"{stats['current']} {'day' if stats['current'] == 1 else 'days'}", "current streak"),
        (f"{stats['longest']} days", "longest streak"),
        (f"{stats['repos']}", "public repositories"),
    ]
    pad, gap = 28, 16
    tile_w = (WIDTH - 2 * pad - gap * (len(tiles) - 1)) / len(tiles)
    parts = []
    for i, (value, label) in enumerate(tiles):
        x = pad + i * (tile_w + gap)
        parts.append(
            f'<g class="in" style="animation-delay:{i * 0.08:.2f}s">'
            f'<text x="{x:.1f}" y="58" fill="{t["text"]}" font-size="26" font-weight="700">{escape(value)}</text>'
            f'<text x="{x:.1f}" y="80" fill="{t["muted"]}" font-size="13">{escape(label)}</text></g>'
        )
    parts.append(f'<line x1="{pad}" y1="106.5" x2="{WIDTH - pad}" y2="106.5" stroke="{t["border"]}"/>')
    parts.append(f'<text class="in" x="{pad}" y="136" fill="{t["text"]}" font-size="14" font-weight="600">Most used languages</text>')

    # One rounded bar, split into a segment per language.
    bar_w = WIDTH - 2 * pad
    parts.append(f'<clipPath id="bar"><rect x="{pad}" y="150" width="{bar_w}" height="10" rx="5"/></clipPath>')
    parts.append(f'<g clip-path="url(#bar)"><g class="grow">')
    x = pad
    for name, share, color in langs:
        w = share * bar_w
        parts.append(f'<rect x="{x:.2f}" y="150" width="{w + 0.5:.2f}" height="10" fill="{color}"/>')
        x += w
    parts.append("</g></g>")

    # Legend: name and share, flowing left to right.
    x = pad
    for i, (name, share, color) in enumerate(langs):
        label = f"{name} {share * 100:.1f}%"
        parts.append(
            f'<g class="in" style="animation-delay:{0.5 + i * 0.06:.2f}s">'
            f'<circle cx="{x + 5}" cy="186" r="5" fill="{color}"/>'
            f'<text x="{x + 16}" y="190.5" fill="{t["muted"]}" font-size="13">{escape(label)}</text></g>'
        )
        x += 16 + len(label) * 7.4 + 24
    return card(216, theme, "\n".join(parts), "GitHub stats and most used languages")


def holiday_season(today=None):
    """December 1 to January 6: the calendar robot wears a Santa hat."""
    today = today or dt.date.today()
    return today.month == 12 or (today.month == 1 and today.day <= 6)


def mini_robot(t, beam_to, hat=False):
    """A small version of the header's robot, centred on x=0, with a scanning beam below it."""
    stroke = f'stroke="{t["stroke"]}" stroke-width="1.5" stroke-linejoin="round"'
    if hat:
        # The hat's tip trails behind, since the robot moves to the right.
        top = f"""<path d="M12 8 Q9 -4 -3 -6 Q-12 -7 -16 0 Q-10 -2 -6 -1 Q-10 3 -12 8 Z" fill="{t['hat']}" {stroke}/>
  <rect x="-15.5" y="5.5" width="31" height="7" rx="3.5" fill="{t['fur']}" {stroke}/>
  <circle cx="-16.5" cy="0.5" r="2.8" fill="{t['fur']}" {stroke}/>"""
    else:
        top = f"""<line x1="0" y1="10" x2="0" y2="5" stroke="{t['stroke']}" stroke-width="1.75" stroke-linecap="round"/>
  <circle class="led" cx="0" cy="3.5" r="2.5" fill="{t['accent']}"/>"""
    head = f"""<rect x="-14" y="10" width="28" height="21" rx="7.5" fill="{t['shell']}" stroke="{t['stroke']}" stroke-width="1.75"/>"""
    # The antenna sits behind the head; the hat sits on top of it.
    under, over = ("", top) if hat else (top, "")
    return f"""<defs><linearGradient id="beam" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="{t['accent']}" stop-opacity=".45"/>
  <stop offset="1" stop-color="{t['accent']}" stop-opacity=".04"/>
</linearGradient></defs>
<polygon points="-3,45 3,45 13,{beam_to} -13,{beam_to}" fill="url(#beam)"/>
<g class="bob">
  {under}
  {head}
  <rect x="-10" y="14" width="20" height="13" rx="4" fill="{t['screen']}"/>
  <circle class="eye" cx="-4.5" cy="20.5" r="2" fill="{t['eye']}"/>
  <circle class="eye" cx="4.5" cy="20.5" r="2" fill="{t['eye']}"/>
  <rect x="-9" y="32" width="18" height="12" rx="5" fill="{t['shell']}" stroke="{t['stroke']}" stroke-width="1.75"/>
  <circle cx="0" cy="44" r="2.5" fill="{t['accent']}"/>
  {over}
</g>"""


def snow(t, height, count=30, seed=3):
    """Falling snow (the same flakes as the header), plus its styles. Drawn behind the grid."""
    rng = random.Random(seed)  # fixed seed, so the snow does not change from day to day
    flakes = []
    for i in range(count):
        x = round(rng.uniform(16, WIDTH - 16), 1)
        fall = round(rng.uniform(6, 11), 1)
        delay = round(-rng.uniform(0, fall), 1)  # already falling when the image loads
        sway = round(rng.uniform(2.4, 4.2), 1)
        opacity = round(rng.uniform(.7, 1), 2)
        if i % 3 == 0:
            shape = (f'<path class="star" transform="translate({x} 0) scale({round(rng.uniform(1.3, 1.9), 2)})" '
                     'd="M-4 0H4M-2-3.5L2 3.5M-2 3.5L2-3.5"/>')
        else:
            shape = f'<circle cx="{x}" cy="0" r="{round(rng.uniform(2, 3.4), 1)}"/>'
        flakes.append(f'<g class="fall" style="animation-duration:{fall}s;animation-delay:{delay}s;opacity:{opacity}">'
                      f'<g class="sway" style="animation-duration:{sway}s">{shape}</g></g>')
    # Clipped to the card's rounded corners, so no flake crosses its border.
    group = (f'<clipPath id="card"><rect x="1" y="1" width="{WIDTH - 2}" height="{height - 2}" rx="11"/></clipPath>\n'
             '<g class="snow" clip-path="url(#card)" aria-hidden="true">\n' + "\n".join(flakes) + "\n</g>")
    style = f"""  .snow circle {{ fill: {t['snow']}; }}
  .snow .star {{ fill: none; stroke: {t['snow']}; stroke-width: 1.6; stroke-linecap: round; }}
  .fall {{ animation: fall linear infinite; }}
  .sway {{ animation: sway ease-in-out infinite alternate; }}
  @keyframes fall {{ from {{ transform: translateY(-12px); }} to {{ transform: translateY({height + 15}px); }} }}
  @keyframes sway {{ from {{ transform: translateX(-8px); }} to {{ transform: translateX(8px); }} }}
  @media (prefers-reduced-motion: reduce) {{ .snow {{ display: none; }} }}"""
    return group, style


def calendar_svg(theme, weeks, total):
    """The contribution calendar, lit up week by week as a little robot scans across it."""
    t = THEMES[theme]
    cell, step = 11.5, 14.5
    left, top = 62, 84
    delay, sweep, cycle = 0.4, 6.0, 8.0  # the robot crosses the grid in `sweep` seconds
    x0 = left + cell / 2
    x1 = left + (len(weeks) - 1) * step + cell / 2
    grid_bottom = top + 7 * step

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
    parts.append(f'<g class="scan"><g transform="translate(0 18)">{mini_robot(t, grid_bottom - 20, hat=holiday_season())}</g></g>')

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
    if holiday_season():
        flakes, snow_style = snow(t, height)
        # Snow goes first, so it falls behind everything. A solid block behind the squares hides
        # each flake completely while it passes the grid, instead of letting bits show in the gaps.
        grid_w = (len(weeks) - 1) * step + cell
        backing = f'<rect x="{left - 2:g}" y="{top - 2:g}" width="{grid_w + 4:g}" height="{6 * step + cell + 4:g}" rx="3" fill="{t["bg"]}"/>'
        parts[:0] = [flakes, backing]
        style += "\n" + snow_style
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
        }
        for name, svg in files.items():
            with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                f.write(svg)
    print(f"Wrote stats for {login} to {out}: {stats}")


if __name__ == "__main__":
    main()
