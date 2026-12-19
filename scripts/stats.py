"""Draw the profile's GitHub stats as SVG files, in a light and a dark version.

Runs in this repo's GitHub Action once a day, so the README never depends on a
third-party stats service. Python standard library only.

    GITHUB_TOKEN=... python scripts/stats.py <github-user> <output-dir>
"""

import datetime as dt
import json
import os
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
        "bg": "#f6f8fa", "border": "#d1d9e0", "text": "#1f2328", "muted": "#59636e",
        "cells": ["#eff2f5", "#b6e3ff", "#54aeff", "#0969da", "#0a3069"],
    },
    "dark": {
        "bg": "#151b23", "border": "#3d444d", "text": "#f0f6fc", "muted": "#9198a1",
        "cells": ["#212830", "#0c2d6b", "#1158c7", "#388bfd", "#9ecbff"],
    },
}
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Noto Sans', Helvetica, Arial, sans-serif"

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


def card(height, theme, body, title):
    t = THEMES[theme]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<style>
  text {{ font-family: {SANS}; }}
  .in {{ opacity: 0; animation: in .6s ease-out forwards; }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
  .grow {{ transform-box: fill-box; transform-origin: left; transform: scaleX(0); animation: grow .9s cubic-bezier(.2,.7,.2,1) .3s forwards; }}
  @keyframes grow {{ to {{ transform: scaleX(1); }} }}
  .cell {{ opacity: 0; animation: cell .4s ease-out forwards; }}
  @keyframes cell {{ to {{ opacity: 1; }} }}
  @media (prefers-reduced-motion: reduce) {{
    .in, .cell {{ animation: none; opacity: 1; }}
    .grow {{ animation: none; transform: none; }}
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


def calendar_svg(theme, weeks, total):
    t = THEMES[theme]
    cell, step = 11.5, 14.5
    left, top = 62, 66
    parts = [
        f'<text class="in" x="28" y="30" fill="{t["text"]}" font-size="14" font-weight="600">'
        f'{total:,} contributions in the last year</text>'
    ]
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
        for day in week["contributionDays"]:
            row = (dt.date.fromisoformat(day["date"]).weekday() + 1) % 7  # Sunday on top, like GitHub
            fill = t["cells"][LEVELS.index(day["contributionLevel"])]
            parts.append(
                f'<rect class="cell" style="animation-delay:{col * 0.012:.3f}s" x="{x:g}" y="{top + row * step:g}" '
                f'width="{cell}" height="{cell}" rx="2.5" fill="{fill}"/>'
            )

    # "Less ... More" legend, bottom right.
    y = top + 7 * step + 12
    x = left + 47 * step + cell - 32  # so "More" ends where the grid ends
    parts.append(f'<text x="{x - 8:g}" y="{y + 9.5:g}" fill="{t["muted"]}" font-size="11" text-anchor="end">Less</text>')
    for i, color in enumerate(t["cells"]):
        parts.append(f'<rect x="{x + i * step:g}" y="{y:g}" width="{cell}" height="{cell}" rx="2.5" fill="{color}"/>')
    parts.append(f'<text x="{x + 5 * step + 4:g}" y="{y + 9.5:g}" fill="{t["muted"]}" font-size="11">More</text>')
    return card(round(y + 32), theme, "\n".join(parts), f"{total:,} contributions in the last year")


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
        }
        for name, svg in files.items():
            with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                f.write(svg)
    print(f"Wrote stats for {login} to {out}: {stats}")


if __name__ == "__main__":
    main()
