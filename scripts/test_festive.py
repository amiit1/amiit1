"""Checks that the robot changes its look on the right days, by pretending it is each date.

    python -m unittest discover -s scripts -v
"""

import datetime as dt
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import festive
import stats

ASSETS = os.path.join(stats.ROOT, "assets")

# (date, expected occasion), including the day before and after each one.
CALENDAR = [
    ("2026-11-30", None),
    ("2026-12-01", "christmas"),
    ("2026-12-19", "christmas"),
    ("2026-12-31", "christmas"),
    ("2027-01-01", "new-year"),
    ("2027-01-02", "christmas"),
    ("2027-01-06", "christmas"),
    ("2027-01-07", None),
    ("2027-02-13", None),
    ("2027-02-14", "valentines"),
    ("2027-02-15", None),
    ("2027-03-20", None),
    ("2027-03-21", "holi"),
    ("2027-03-22", "holi"),
    ("2027-03-23", None),
    ("2027-04-13", None),
    ("2027-04-14", "nepali-new-year"),
    ("2027-04-15", None),
    ("2027-09-29", None),
    ("2027-09-30", "dashain"),
    ("2027-10-10", "dashain"),
    ("2027-10-14", "dashain"),
    ("2027-10-15", None),
    ("2027-10-26", None),
    ("2027-10-27", "tihar"),
    ("2027-10-31", "tihar"),  # Tihar's last day is also Halloween: the festival wins
    ("2027-11-01", None),
    ("2026-10-31", "halloween"),
    ("2028-04-13", "nepali-new-year"),
    ("2028-10-31", "halloween"),
]

# What each occasion should leave in the header: something from its accessory and its effect.
MARKS = {
    "christmas": ('class="acc"', 'class="fx"', "Hi!"),
    "new-year": ('class="acc"', "fx-spin", "Happy New Year!"),
    "valentines": ("acc-beat", "fx-rise", "Happy Valentine&#39;s!"),
    "holi": ('class="acc"', "fx-puff", "Happy Holi!"),
    "nepali-new-year": ('class="acc"', "fx-spin", "Happy New Year!"),
    "dashain": ('class="acc"', "fx-kite", "Happy Dashain!"),
    "tihar": ('class="acc"', "fx-twinkle", "Happy Tihar!"),
    "halloween": ('class="acc"', "fx-flap", "Happy Halloween!"),
}


def template(part, theme):
    with open(os.path.join(ASSETS, f"{part}-{theme}.svg"), encoding="utf-8") as f:
        return f.read()


def fake_user():
    """A year of made-up contributions, shaped like the GitHub API's answer."""
    start = dt.date(2025, 12, 21)
    weeks = []
    for w in range(53):
        days = []
        for d in range(7):
            day = start + dt.timedelta(days=7 * w + d)
            count = (w * 7 + d) % 5
            days.append({"date": day.isoformat(), "contributionCount": count,
                         "contributionLevel": festive_level(count)})
        weeks.append({"contributionDays": days})
    langs = {"edges": [{"size": 100, "node": {"name": "Python", "color": "#3572A5"}}]}
    return {
        "repositories": {"totalCount": 1, "nodes": [{"languages": langs}]},
        "contributionsCollection": {"contributionCalendar": {"totalContributions": 400, "weeks": weeks}},
    }


def festive_level(count):
    return stats.LEVELS[min(count, 4)]


class OccasionDates(unittest.TestCase):
    def test_each_date(self):
        for day, expected in CALENDAR:
            with self.subTest(day=day):
                self.assertEqual(festive.occasion(dt.date.fromisoformat(day)), expected)

    def test_profile_date_overrides_today(self):
        with mock.patch.dict(os.environ, {"PROFILE_DATE": "2027-01-01"}):
            self.assertEqual(festive.today(), dt.date(2027, 1, 1))
            self.assertEqual(festive.occasion(), "new-year")

    def test_every_dated_festival_has_a_look(self):
        for year, entries in festive.DATED.items():
            for first, last, name in entries:
                with self.subTest(year=year, name=name):
                    self.assertIn(name, festive.LOOKS)
                    self.assertLessEqual(dt.date.fromisoformat(first), dt.date.fromisoformat(last))

    def test_missing_dates_are_reported(self):
        self.assertEqual(festive.missing_festivals(2027), [])
        self.assertEqual(festive.missing_festivals(2028), ["dashain", "holi", "tihar"])


class Decorate(unittest.TestCase):
    def test_ordinary_day_wears_the_dhaka_topi(self):
        for part in ("header", "footer"):
            for theme in stats.THEMES:
                with self.subTest(part=part, theme=theme):
                    svg = festive.decorate(template(part, theme), part, theme, None)
                    ET.fromstring(svg)
                    self.assertIn('fill="url(#dhaka)"', svg)
                    self.assertIn(".stalk { display: none; }", svg)  # the topi covers the antenna
                    self.assertNotIn('class="fx"', svg)  # no snow, confetti or other effect
                    self.assertIn("Hi!" if part == "header" else "Bye!", svg)

    def test_each_occasion_dresses_the_header_and_footer(self):
        for name, (acc, fx, greeting) in MARKS.items():
            for theme in stats.THEMES:
                with self.subTest(occasion=name, theme=theme):
                    header = festive.decorate(template("header", theme), "header", theme, name)
                    footer = festive.decorate(template("footer", theme), "footer", theme, name)
                    for svg in (header, footer):
                        ET.fromstring(svg)  # still a valid SVG
                        self.assertIn(acc, svg)
                        self.assertIn(fx, svg)
                        self.assertNotIn("url(#dhaka)", svg)  # the occasion's look replaces the topi
                    self.assertIn(greeting, header)
                    self.assertIn("Bye!", footer)

    def test_hats_hide_the_antenna(self):
        for name in (None, "christmas", "new-year", "halloween"):
            svg = festive.decorate(template("header", "light"), "header", "light", name)
            self.assertIn(".stalk { display: none; }", svg)
        heart = festive.decorate(template("header", "light"), "header", "light", "valentines")
        self.assertIn(".wave, .led { display: none; }", heart)
        self.assertNotIn(".stalk { display: none; }", heart)


class DailyRun(unittest.TestCase):
    """The whole daily run, on pretend dates, with the GitHub API replaced by made-up data."""

    def run_on(self, day):
        env = {"PROFILE_DATE": day, "GITHUB_TOKEN": "test"}
        with tempfile.TemporaryDirectory() as out:
            with mock.patch.dict(os.environ, env), mock.patch.object(stats, "fetch", return_value=fake_user()), \
                    mock.patch("sys.argv", ["stats.py", "amiit1", out]), mock.patch("builtins.print"):
                stats.main()
            files = {}
            for name in os.listdir(out):
                with open(os.path.join(out, name), encoding="utf-8") as f:
                    files[name] = f.read()
        return files

    def test_all_images_are_written_and_valid(self):
        files = self.run_on("2027-03-01")
        expected = {f"{n}-{t}.svg" for n in ("header", "footer", "calendar", "overview", "terminal", "techstack") for t in stats.THEMES}
        self.assertEqual(set(files), expected)
        for name, svg in files.items():
            with self.subTest(file=name):
                ET.fromstring(svg)

    def test_the_look_switches_with_the_date(self):
        for day, name in CALENDAR:
            with self.subTest(day=day):
                files = self.run_on(day)
                header, calendar = files["header-light.svg"], files["calendar-light.svg"]
                if name is None:
                    # Back to the everyday look: the Dhaka topi on every robot, and no effects.
                    self.assertIn("url(#dhaka)", header)
                    self.assertIn("url(#dhaka-mini)", calendar)
                    self.assertIn("url(#dhaka-mini)", files["overview-light.svg"])
                    self.assertNotIn('class="fx"', header + calendar + files["terminal-light.svg"] + files["overview-light.svg"] + files["techstack-light.svg"])
                else:
                    acc, fx, greeting = MARKS[name]
                    self.assertNotIn("url(#dhaka", header + calendar)
                    self.assertIn(fx, header)
                    self.assertIn(greeting, header)
                    # Falling effects (snow, confetti, hearts, colours) fill every card too.
                    falls = festive.LOOKS[name][1] in festive.FALLING
                    for card in ("calendar", "terminal", "overview", "techstack"):
                        self.assertEqual('class="fx"' in files[f"{card}-light.svg"], falls, card)

    def test_every_day_for_thirteen_months(self):
        """A full run for every day from Dec 1, 2026 to Dec 31, 2027: every image is valid, no image
        repeats an id (which would make one shape borrow another's pattern or clip), nothing prints
        "None", and each occasion shows on exactly its days."""
        day, last, days_by_look = dt.date(2026, 12, 1), dt.date(2027, 12, 31), {}
        while day <= last:
            files = self.run_on(day.isoformat())
            look = festive.occasion(day)
            days_by_look[look] = days_by_look.get(look, 0) + 1
            for name, svg in files.items():
                with self.subTest(day=day.isoformat(), file=name):
                    ids = [el.get("id") for el in ET.fromstring(svg).iter() if el.get("id")]
                    self.assertEqual(len(ids), len(set(ids)), "an id is used twice")
                    self.assertNotIn("None", svg)
            with self.subTest(day=day.isoformat()):
                for part in ("header", "footer"):
                    self.assertEqual("url(#dhaka)" in files[f"{part}-light.svg"], look is None)
            day += dt.timedelta(days=1)
        self.assertEqual(days_by_look, {
            "christmas": 31 + 5 + 31,  # Dec 2026, Jan 2-6, Dec 2027
            "new-year": 1, "valentines": 1, "holi": 2, "nepali-new-year": 1,
            "dashain": 15, "tihar": 5,  # Halloween 2027 falls on Tihar's last day, so Tihar shows
            None: 396 - 67 - 1 - 1 - 2 - 1 - 15 - 5,
        })


if __name__ == "__main__":
    unittest.main()
