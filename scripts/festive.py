"""Festive looks for the profile's robot.

Each day the stats Action asks occasion() what today is, then dresses the robots
in the header, footer and calendar for it: an accessory (a hat, a tika, a
garland...), an effect around the robot (snow, confetti, kites...) and a greeting
in the header's speech bubble. On ordinary days the robots wear a Nepali Dhaka topi.

Fixed-date occasions repeat every year. Festivals that follow the lunar calendar
move, so they are listed per year in DATED. Nepal publishes the official dates
early each year: add them then (the Action shows a warning while any are missing).

Preview any day with PROFILE_DATE, for example PROFILE_DATE=2027-10-29.
"""

import datetime as dt
import os
import random

# name: (accessory, effect, greeting in the header's speech bubble; None keeps "Hi!")
LOOKS = {
    "christmas": ("santa", "snow", None),
    "new-year": ("party", "confetti", "Happy New Year!"),
    "valentines": ("heart", "hearts", "Happy Valentine's!"),
    "halloween": ("witch", "bats", "Happy Halloween!"),
    "holi": ("splash", "colors", "Happy Holi!"),
    "nepali-new-year": ("party", "confetti", "Happy New Year!"),
    "dashain": ("tika", "kites", "Happy Dashain!"),
    "tihar": ("garland", "lights", "Happy Tihar!"),
}

# Ordinary days: the robot wears a Nepali Dhaka topi.
EVERYDAY = ("dhaka", None, None)

# Same dates every year: (first day, last day, occasion), each as (month, day).
FIXED = [
    ((1, 1), (1, 1), "new-year"),
    ((1, 2), (1, 6), "christmas"),
    ((2, 14), (2, 14), "valentines"),
    ((10, 31), (10, 31), "halloween"),
    ((12, 1), (12, 31), "christmas"),
]

# Festivals that follow the lunar calendar, checked against Hamro Patro
# (https://www.hamropatro.com/calendar/<BS year>/<month>/).
DATED = {
    2027: [
        # Confirmed on Hamro Patro (Falgun 2083): Fagu Purnima on Mar 21 in the hills, Terai Holi on Mar 22.
        ("2027-03-21", "2027-03-22", "holi"),
        # Confirmed on Hamro Patro: Baishakh 1, 2084 is Apr 14.
        ("2027-04-14", "2027-04-14", "nepali-new-year"),
        # Not yet on Hamro Patro (Asoj and Kartik 2084 list no festivals as of Dec 2026).
        # Expected dates from other calendars: confirm and correct once Hamro Patro has them.
        ("2027-09-30", "2027-10-14", "dashain"),  # Ghatasthapana to Kojagrat Purnima
        ("2027-10-27", "2027-10-31", "tihar"),  # Kag Tihar to Bhai Tika
    ],
    2028: [
        # Confirmed on Hamro Patro: Baishakh 1, 2085 is Apr 13. Other 2028 festivals are not published yet.
        ("2028-04-13", "2028-04-13", "nepali-new-year"),
    ],
}
FESTIVALS = {"holi", "nepali-new-year", "dashain", "tihar"}

COLORS = {
    "light": {"snow": "#6aaee8", "bat": "#30363d", "hat": "#cf222e", "fur": "#ffffff", "stroke": "#1f2328"},
    "dark": {"snow": "#e6edf3", "bat": "#9198a1", "hat": "#da3633", "fur": "#e6edf3", "stroke": "#9198a1"},
}
PARTY = ["#e5534b", "#f2cc60", "#57ab5a", "#539bf5", "#b083f0", "#f0883e"]
PURPLE, YELLOW, ORANGE, RED = "#8250df", "#f2cc60", "#f0883e", "#e5534b"
FALLING = {"snow", "confetti", "hearts", "colors"}  # effects that also suit the calendar card


def dress(name):
    """(accessory, effect, greeting) for an occasion, or the everyday look when name is None."""
    return LOOKS[name] if name else EVERYDAY


def today():
    """Today's date, or PROFILE_DATE (YYYY-MM-DD) to preview another day."""
    override = os.environ.get("PROFILE_DATE")
    return dt.date.fromisoformat(override) if override else dt.date.today()


def occasion(day=None):
    """The occasion for a day, or None on an ordinary day. Lunar festivals win over fixed days."""
    day = day or today()
    for first, last, name in DATED.get(day.year, []):
        if dt.date.fromisoformat(first) <= day <= dt.date.fromisoformat(last):
            return name
    for (m1, d1), (m2, d2), name in FIXED:
        if dt.date(day.year, m1, d1) <= day <= dt.date(day.year, m2, d2):
            return name
    return None


def missing_festivals(year):
    return sorted(FESTIVALS - {name for _, _, name in DATED.get(year, [])})


# --- Effects around the robot -------------------------------------------------

def effect(kind, theme, x_min, x_max, height, seed=7, spots=(), sky=None):
    """An effect's SVG group and CSS. Drawn first, so it sits behind everything else.

    spots: where kites fly. sky: (top, bottom) of the band bats fly in, kept clear of any text.
    """
    c = COLORS[theme]
    rng = random.Random(seed)  # fixed seed: the same layout every day
    items = []
    # Wider areas get more pieces, so the effect looks equally dense everywhere.
    density = min(max((x_max - x_min) / 330, 1), 2)
    n = lambda base: round(base * density)

    def drift(inner, rise=False):
        """Wrap a shape so it falls (or rises) at its own pace, swaying a little."""
        dur = round(rng.uniform(6, 11), 1)
        delay = round(-rng.uniform(0, dur), 1)  # already moving when the image loads
        sway = round(rng.uniform(2.4, 4.2), 1)
        opacity = round(rng.uniform(.7, 1), 2)
        move = "fx-rise" if rise else "fx-fall"
        return (f'<g class="{move}" style="animation-duration:{dur}s;animation-delay:{delay}s;opacity:{opacity}">'
                f'<g class="fx-sway" style="animation-duration:{sway}s">{inner}</g></g>')

    css = f"""    .fx-fall {{ animation: fx-fall linear infinite; }}
    .fx-rise {{ animation: fx-rise linear infinite; }}
    .fx-sway {{ animation: fx-sway ease-in-out infinite alternate; }}
    @keyframes fx-fall {{ from {{ transform: translateY(-14px); }} to {{ transform: translateY({height + 16}px); }} }}
    @keyframes fx-rise {{ from {{ transform: translateY({height + 14}px); }} to {{ transform: translateY(-16px); }} }}
    @keyframes fx-sway {{ from {{ transform: translateX(-8px); }} to {{ transform: translateX(8px); }} }}
    @media (prefers-reduced-motion: reduce) {{ .fx {{ display: none; }} }}
"""
    if kind == "snow":
        for i in range(n(26)):
            x = round(rng.uniform(x_min, x_max), 1)
            if i % 3 == 0:
                shape = (f'<path transform="translate({x} 0) scale({round(rng.uniform(1.3, 1.9), 2)})" fill="none" '
                         f'stroke="{c["snow"]}" stroke-width="1.6" stroke-linecap="round" d="M-4 0H4M-2-3.5L2 3.5M-2 3.5L2-3.5"/>')
            else:
                shape = f'<circle cx="{x}" cy="0" r="{round(rng.uniform(2, 3.4), 1)}" fill="{c["snow"]}"/>'
            items.append(drift(shape))

    elif kind == "confetti":
        for i in range(n(30)):
            x = round(rng.uniform(x_min, x_max), 1)
            spin = round(rng.uniform(1, 2.4), 1)
            piece = (f'<g class="fx-spin" style="animation-duration:{spin}s">'
                     f'<rect x="{x - 2}" y="-4" width="4" height="8" rx="1" fill="{PARTY[i % len(PARTY)]}"/></g>')
            items.append(drift(piece))
        css += """    .fx-spin { transform-box: fill-box; transform-origin: center; animation: fx-spin linear infinite; }
    @keyframes fx-spin { to { transform: rotate(360deg) scaleX(.4); } }
"""

    elif kind == "hearts":
        for i in range(n(16)):
            x = round(rng.uniform(x_min, x_max), 1)
            s = round(rng.uniform(.9, 1.5), 2)
            color = RED if i % 2 else "#f47eb0"
            heart = f'<path transform="translate({x} 0) scale({s})" fill="{color}" d="M0 4C-6 0-5-6 0-3C5-6 6 0 0 4Z"/>'
            items.append(drift(heart, rise=True))

    elif kind == "colors":
        # Holi: clouds of coloured powder that drift up, grow and fade.
        for i in range(n(22)):
            x = round(rng.uniform(x_min, x_max), 1)
            dur = round(rng.uniform(4, 7), 1)
            delay = round(-rng.uniform(0, dur), 1)
            puff = (f'<g class="fx-up" style="animation-duration:{dur}s;animation-delay:{delay}s">'
                    f'<circle class="fx-puff" style="animation-duration:{dur}s;animation-delay:{delay}s" cx="{x}" cy="0" '
                    f'r="{round(rng.uniform(4, 7), 1)}" fill="{PARTY[i % len(PARTY)]}"/></g>')
            items.append(puff)
        css += f"""    .fx-up {{ animation: fx-up ease-out infinite; }}
    @keyframes fx-up {{ from {{ transform: translateY({height + 8}px); }} to {{ transform: translateY({round(height * .25)}px); }} }}
    .fx-puff {{ transform-box: fill-box; transform-origin: center; animation: fx-puff ease-out infinite; }}
    @keyframes fx-puff {{ from {{ transform: scale(.5); opacity: .9; }} to {{ transform: scale(2); opacity: 0; }} }}
"""

    elif kind == "lights":
        # Tihar: a string of lights hanging along the top, twinkling one after another.
        y0, sag = 6, 22
        mid = (x_min + x_max) / 2
        items.append(f'<path d="M{x_min} {y0} Q{mid} {y0 + 2 * sag} {x_max} {y0}" fill="none" stroke="{c["stroke"]}" '
                     f'stroke-width="1.2" opacity=".6"/>')
        count = int((x_max - x_min) / 22)
        for i in range(1, count):
            u = i / count
            x = (1 - u) ** 2 * x_min + 2 * (1 - u) * u * mid + u ** 2 * x_max
            y = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * (y0 + 2 * sag) + u ** 2 * y0 + 4
            color = [YELLOW, ORANGE, RED, "#ffd27a"][i % 4]
            items.append(f'<g class="fx-twinkle" style="animation-delay:{(i * .23) % 1.8:.2f}s">'
                         f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{color}" opacity=".25"/>'
                         f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.4" fill="{color}"/></g>')
        css += """    .fx-twinkle { animation: fx-twinkle 1.8s ease-in-out infinite; }
    @keyframes fx-twinkle { 50% { opacity: .3; } }
"""

    elif kind == "kites":
        # Dashain: kites bobbing in the wind, their strings running off the bottom edge.
        for i, (x, y) in enumerate(spots):
            fill, stripe = [(ORANGE, RED), ("#539bf5", YELLOW), (PURPLE, YELLOW)][i % 3]
            items.append(
                f'<g class="fx-kite" style="animation-delay:{-i * 1.3}s">'
                f'<path d="M{x} {y + 14} Q{x - 30} {(y + height) / 2} {x - 50} {height + 6}" fill="none" stroke="{c["stroke"]}" '
                f'stroke-width="1" opacity=".5"/>'
                f'<g class="fx-flutter" style="animation-delay:{-i * .7}s">'
                f'<polygon points="{x},{y - 14} {x + 10},{y} {x},{y + 14} {x - 10},{y}" fill="{fill}" stroke="{c["stroke"]}" '
                f'stroke-width="1.5" stroke-linejoin="round"/>'
                f'<polygon points="{x},{y - 14} {x + 10},{y} {x},{y}" fill="{stripe}" opacity=".85"/>'
                f'<path d="M{x} {y + 14} q4 6 0 10 q-4 6 0 10" fill="none" stroke="{stripe}" stroke-width="2"/>'
                f'</g></g>')
        css += """    .fx-kite { animation: fx-kite 4s ease-in-out infinite; }
    @keyframes fx-kite { 50% { transform: translate(6px, -6px); } }
    .fx-flutter { transform-box: fill-box; transform-origin: center; animation: fx-flutter 1.6s ease-in-out infinite; }
    @keyframes fx-flutter { 0%, 100% { transform: rotate(-6deg); } 50% { transform: rotate(6deg); } }
"""

    elif kind == "bats":
        # Halloween: a few bats flapping across.
        span = x_max - x_min + 120  # start and end fully out of view, wings and sway included
        for i in range(n(4)):
            y = round(rng.uniform(*(sky or (16, height * .55))))
            dur = round(rng.uniform(8, 13), 1)
            delay = round(-rng.uniform(0, dur), 1)
            items.append(
                f'<g class="fx-fly" style="animation-duration:{dur}s;animation-delay:{delay}s">'
                f'<g class="fx-sway" style="animation-duration:{round(rng.uniform(1.2, 2), 1)}s">'
                f'<g transform="translate({x_min - 60} {y}) scale(1.9)"><path class="fx-flap" fill="{c["bat"]}" '
                f'd="M0 0Q-4-5-11-3Q-8 0-9 4Q-5 1 0 4Q5 1 9 4Q8 0 11-3Q4-5 0 0Z"/></g></g></g>')
        css += f"""    .fx-fly {{ animation: fx-fly linear infinite; }}
    @keyframes fx-fly {{ from {{ transform: translateX(0); }} to {{ transform: translateX({span}px); }} }}
    .fx-flap {{ transform-box: fill-box; transform-origin: center; animation: fx-flap .3s ease-in-out infinite alternate; }}
    @keyframes fx-flap {{ to {{ transform: scaleY(.6); }} }}
"""
    else:
        return "", ""

    group = '  <g class="fx" aria-hidden="true">\n    ' + "\n    ".join(items) + "\n  </g>\n"
    return group, css


# --- Accessories on the big robot (header and footer) -------------------------

# The Dhaka fabric: rows of red and green triangles with small black diamonds on cream.
DHAKA = """<pattern id="{id}" width="8" height="12" patternUnits="userSpaceOnUse" patternTransform="scale({scale})">
  <rect width="8" height="12" fill="#f4ede2"/>
  <path d="M0 4 L4 0 L8 4 Z" fill="#b8312f"/>
  <path d="M2 6 L4 4.6 L6 6 L4 7.4 Z" fill="#2b2b2b"/>
  <path d="M0 8 L4 12 L8 8 Z" fill="#2f7d4a"/>
  <circle cx="0" cy="6" r=".9" fill="#e08a2c"/><circle cx="8" cy="6" r=".9" fill="#e08a2c"/>
</pattern>"""

def accessory(kind, theme, flip=False):
    """(SVG, CSS, what to hide) for the big robot. Coordinates match its head: x 712-792, top at y 40.

    What to hide: "antenna" under a hat, "light" when the accessory replaces the antenna light.
    """
    c = COLORS[theme]
    line = 'stroke="var(--stroke)" stroke-width="2.5" stroke-linejoin="round"'
    wiggle = """    .acc-wiggle { transform-origin: 752px 41px; animation: acc-wiggle 3.4s ease-in-out infinite; }
    @keyframes acc-wiggle { 0%, 100% { transform: rotate(-2deg); } 50% { transform: rotate(2deg); } }
"""
    if kind == "dhaka":
        # Taller on one side, with a gently slanted top, like a real topi.
        svg = (f'<defs>{DHAKA.format(id="dhaka", scale=1)}</defs>'
               f'<g class="acc-wiggle"><path d="M714 46 L720 10 Q752 5 784 17 L790 46 Z" fill="url(#dhaka)" {line}/>'
               f'<path d="M714.5 40 L789.5 40" stroke="#8a1f1d" stroke-width="3" opacity=".55"/></g>')
        return svg, wiggle, "antenna"
    if kind == "santa":
        # The tip flops away from the speech bubble: left in the header, right in the footer.
        if flip:
            hat, pompom = "M714 44 Q722 12 760 7 Q792 5 806 25 Q790 19 778 23 Q788 32 790 44 Z", 807
        else:
            hat, pompom = "M790 44 Q782 12 744 7 Q712 5 698 25 Q714 19 726 23 Q716 32 714 44 Z", 697
        svg = (f'<g class="acc-wiggle"><path d="{hat}" fill="{c["hat"]}" {line}/>'
               f'<rect x="706" y="34" width="92" height="14" rx="7" fill="{c["fur"]}" {line}/>'
               f'<circle cx="{pompom}" cy="26" r="7" fill="{c["fur"]}" {line}/></g>')
        return svg, wiggle, "antenna"
    if kind == "party":
        svg = (f'<g class="acc-wiggle"><path d="M730 44 L754 2 L778 44 Z" fill="{PURPLE}" {line}/>'
               f'<circle cx="746" cy="30" r="2.6" fill="{YELLOW}"/><circle cx="759" cy="20" r="2.6" fill="{YELLOW}"/>'
               f'<circle cx="764" cy="34" r="2.6" fill="{YELLOW}"/>'
               f'<rect x="724" y="37" width="60" height="9" rx="4.5" fill="{YELLOW}" {line}/>'
               f'<circle cx="754" cy="4" r="5.5" fill="{YELLOW}" {line}/></g>')
        return svg, wiggle, "antenna"
    if kind == "witch":
        svg = (f'<g class="acc-wiggle"><ellipse cx="752" cy="42" rx="46" ry="7" fill="#4b2a7a" {line}/>'
               f'<path d="M730 40 Q742 22 748 6 Q760 -2 782 8 Q768 12 764 20 Q770 30 774 40 Z" fill="#4b2a7a" {line}/>'
               f'<path d="M733 32 L771 32 L773 39 L731 39 Z" fill="{ORANGE}"/></g>')
        return svg, wiggle, "antenna"
    if kind == "heart":
        svg = (f'<g transform="translate(752 20)"><path class="acc-beat" fill="{RED}" stroke="var(--stroke)" '
               f'stroke-width="1.5" d="M0 7.8C-10.4 0-9.1-9.1 0-3.9C9.1-9.1 10.4 0 0 7.8Z"/></g>')
        css = """    .acc-beat { transform-box: fill-box; transform-origin: center; animation: acc-beat 1.2s ease-in-out infinite; }
    @keyframes acc-beat { 20% { transform: scale(1.25); } }
"""
        return svg, css, "light"
    if kind == "splash":
        # Holi: splashes of colour on the robot.
        dots = [(716, 74, 4, RED), (719, 80, 2.4, RED), (787, 58, 3.6, "#57ab5a"), (783, 53, 2, "#57ab5a"),
                (764, 44, 3, YELLOW), (733, 146, 4, "#539bf5"), (738, 151, 2.2, "#539bf5"), (775, 116, 3.4, ORANGE)]
        svg = "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/>' for x, y, r, col in dots)
        return svg, "", None
    if kind == "tika":
        # Dashain: a red tika on the forehead and jamara tucked behind the ear.
        svg = ('<path d="M795 61 Q798 47 806 37 M797 62 Q803 51 813 45 M793 61 Q794 49 798 39" fill="none" '
               'stroke="#9bc53d" stroke-width="2.4" stroke-linecap="round"/>'
               f'<ellipse cx="752" cy="45" rx="3.2" ry="4" fill="{RED}"/>')
        return svg, "", None
    if kind == "garland":
        # Tihar: a marigold garland around the neck.
        flowers = []
        for i in range(11):
            u = i / 10
            x = (1 - u) ** 2 * 720 + 2 * (1 - u) * u * 752 + u ** 2 * 784
            y = (1 - u) ** 2 * 104 + 2 * (1 - u) * u * 140 + u ** 2 * 104
            flowers.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.4" fill="{ORANGE if i % 2 else YELLOW}" '
                           f'stroke="var(--stroke)" stroke-width="1"/>')
        return "".join(flowers), "", None
    return "", "", None


def mini_accessory(kind, theme):
    """(SVG, what to hide) for the small calendar robot: head x -14..14, top at y 10."""
    c = COLORS[theme]
    line = f'stroke="{c["stroke"]}" stroke-width="1.5" stroke-linejoin="round"'
    if kind == "dhaka":
        return (f'<defs>{DHAKA.format(id="dhaka-mini", scale=.5)}</defs>'
                f'<path d="M-12.5 12 L-11 -4 Q0 -6.5 11 -1.5 L12.5 12 Z" fill="url(#dhaka-mini)" {line}/>'), "antenna"
    if kind == "santa":
        # The tip trails behind, since the robot moves to the right.
        return (f'<path d="M12 8 Q9 -4 -3 -6 Q-12 -7 -16 0 Q-10 -2 -6 -1 Q-10 3 -12 8 Z" fill="{c["hat"]}" {line}/>'
                f'<rect x="-15.5" y="5.5" width="31" height="7" rx="3.5" fill="{c["fur"]}" {line}/>'
                f'<circle cx="-16.5" cy="0.5" r="2.8" fill="{c["fur"]}" {line}/>'), "antenna"
    if kind == "party":
        return (f'<path d="M-9 11 L1 -9 L10 11 Z" fill="{PURPLE}" {line}/>'
                f'<rect x="-12" y="7.5" width="24" height="5" rx="2.5" fill="{YELLOW}" {line}/>'
                f'<circle cx="1" cy="-9" r="2.6" fill="{YELLOW}" {line}/>'), "antenna"
    if kind == "witch":
        return (f'<ellipse cx="0" cy="11" rx="18" ry="3.2" fill="#4b2a7a" {line}/>'
                f'<path d="M-9 10 Q-4 2 -2 -6 Q4 -9 12 -4 Q6 -3 5 1 Q7 6 9 10 Z" fill="#4b2a7a" {line}/>'), "antenna"
    if kind == "heart":
        return f'<path transform="translate(0 3)" fill="{RED}" {line} d="M0 3C-4 0-3.5-3.5 0-1.5C3.5-3.5 4 0 0 3Z"/>', "light"
    if kind == "tika":
        return f'<ellipse cx="0" cy="12.3" rx="1.4" ry="1.7" fill="{RED}"/>', None
    return "", None


# --- Dressing the header and footer -------------------------------------------

STALK = '<line x1="752" y1="40" x2="752" y2="27"'
MOUTH = '<path class="mouth" d="M745 79 Q752 84 759 79"/>\n'
MOTION = "    @media (prefers-reduced-motion: reduce) {"
HI_BUBBLE = """    <g class="bubble">
      <path d="M812 48 L806 58 L820 48 Z"/>
      <rect x="806" y="24" width="46" height="26" rx="13"/>
      <text class="sans" x="829" y="42" text-anchor="middle">Hi!</text>
    </g>"""


def _swap(svg, old, new):
    assert svg.count(old) == 1, f"expected one {old[:40]!r} in the template"
    return svg.replace(old, new)


def decorate(svg, part, theme, name):
    """Dress a plain header or footer template for an occasion (None: the everyday Dhaka topi)."""
    kind, fx, greeting = dress(name)
    css = ""

    acc, acc_css, hide = accessory(kind, theme, flip=(part == "footer"))
    if acc:
        svg = _swap(svg, MOUTH, MOUTH + f'      <g class="acc">{acc}</g>\n')
        css += acc_css
    if hide:
        svg = _swap(svg, STALK, '<line class="stalk" x1="752" y1="40" x2="752" y2="27"')
        css += "    .wave, .led { display: none; }\n" + ("    .stalk { display: none; }\n" if hide == "antenna" else "")

    height = 200 if part == "header" else 194
    if part == "header":
        # Bats stay above the name; the text starts around y=46.
        group, fx_css = effect(fx, theme, 8, 852, height, seed=7, spots=[(470, 34), (560, 58), (640, 128)], sky=(12, 30))
    else:
        # Bats stay above the line of text, which sits around y=106.
        group, fx_css = effect(fx, theme, 8, 852, height, seed=11, spots=[(818, 128)], sky=(18, 70))
    if group:
        svg = _swap(svg, "  </style>\n", "  </style>\n\n" + group)
        css += fx_css

    if greeting and part == "header":
        # Longer greetings get a wider bubble, on the robot's left where there is room.
        w = round(len(greeting) * 7.4 + 24)
        x = 702 - w
        svg = _swap(svg, HI_BUBBLE, f"""    <g class="bubble" style="transform-origin: right bottom">
      <path d="M{702 - 22} 34 L{708} 44 L{702 - 8} 34 Z"/>
      <rect x="{x}" y="10" width="{w}" height="26" rx="13"/>
      <text class="sans" x="{x + w / 2:g}" y="28" text-anchor="middle">{greeting.replace("'", "&#39;")}</text>
    </g>""")

    css += "    @media (prefers-reduced-motion: reduce) { .acc, .acc * { animation: none !important; } }\n\n"
    first = svg.index(MOTION)
    return svg[:first] + css + svg[first:]
