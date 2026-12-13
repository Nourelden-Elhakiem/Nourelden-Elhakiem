"""Offline release checks. Run from the repository root with unittest discovery."""

import base64
import json
import re
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from unittest.mock import patch

from scripts import activity as a

NS = "{http://www.w3.org/2000/svg}"
ROOT = a.ROOT
DATA = json.loads(a.DATA.read_text(encoding="utf-8"))
MD = (ROOT / "README.md").read_text(encoding="utf-8")
OWNER = a.OWNER


def fixture(count=365, heading=1):
    start = date(2026, 1, 1)
    rows = [
        f'<h2 id="js-contribution-activity-description">{heading} contributions in the last year</h2>'
    ]
    for i in reversed(range(count)):
        key = f"id-{i}"
        title = "1 contribution" if i == count - 1 else "No contributions"
        rows.append(f'<td data-date="{start + timedelta(days=i)}" id="{key}"></td>')
        rows.append(f'<tool-tip for="{key}">{title} on a day.</tool-tip>')
    parser = a.Calendar()
    parser.feed("".join(rows))
    parser.close()
    return parser


class TestActivity(unittest.TestCase):
    def test_current(self):
        for file, text in a.outputs(DATA).items():
            self.assertEqual(file.read_text(encoding="utf-8"), text, file.name)

    def test_parser_handles_padded_week_and_singular(self):
        c = fixture(369).counts()
        self.assertEqual((len(c), min(c), sum(c.values())), (365, "2026-01-05", 1))

    def test_missing_day_or_inconsistent_total_fails(self):
        for parser in (fixture(364), fixture(365, 99)):
            with self.assertRaises(ValueError):
                parser.counts()

    def test_reject_bad_numbers_or_gaps(self):
        day = min(DATA["daily"])
        for bad in (-1, "3", 1.5, True):
            with self.assertRaises(ValueError):
                a.validate({**DATA, "daily": {**DATA["daily"], day: bad}})
        c = DATA["daily"].copy()
        c["1999-01-01"] = c.pop(day)
        with self.assertRaises(ValueError):
            a.validate({**DATA, "daily": c})

    def test_exclude_fork_profile_and_private(self):
        base = {"name": "project", "owner": {"login": OWNER}, "fork": False, "private": False}
        rows = [
            base,
            {**base, "name": "private", "private": True},
            {**base, "name": "fork", "fork": True},
            {**base, "name": OWNER.lower()},
        ]
        counts = {(date.today() - timedelta(days=i)).isoformat(): 0 for i in range(365)}
        with (
            patch.object(a.Calendar, "counts", return_value=counts),
            patch.object(a, "read", side_effect=["", json.dumps(rows), '{"Python":51}']),
        ):
            self.assertEqual(a.pull()["languages"], {"project": {"Python": 51}})

    def test_exact_daily_marks_in_both_projections(self):
        for mobile in (True, False):
            doc = ET.fromstring(a.chart(DATA, mobile))
            values = [e.text.split(" · ") for e in doc.findall(f".//{NS}g/{NS}title")]
            self.assertEqual(len(values), 365)
            self.assertEqual({d: int(n) for d, n in values}, DATA["daily"])

    def test_empty_calendar_and_tied_peaks(self):
        days = {d: 0 for d in DATA["daily"]}
        graph = {**DATA, "daily": days}
        self.assertNotIn('fill="#ffbf76" ', a.chart(graph).split("<polygon")[-1].split("/>")[0])
        for d in list(days)[:2]:
            days[d] = 10
        self.assertEqual(len(re.findall(r'<polygon [^>]*fill="#ffbf76"', a.chart(graph))), 2)

    def test_profile_segment_only(self):
        alt = {**DATA, "daily": dict.fromkeys(DATA["daily"], 0)}
        new = a.outputs(alt)[ROOT / "README.md"]
        self.assertEqual(MD.partition(a.START)[0], new.partition(a.START)[0])
        self.assertEqual(MD.partition(a.END)[2], new.partition(a.END)[2])


class TestReadme(unittest.TestCase):
    def test_image_paths_and_four_covers(self):
        pictures = re.findall(r"<img [^>]+>", MD)
        self.assertEqual(len(pictures), 6)
        self.assertTrue(all(re.search(r'alt="[^"]{20,}"', tag) for tag in pictures))
        self.assertEqual(len(re.findall(r'<p><a href="https://github.com/[^"]+"><picture>', MD)), 4)
        paths = re.findall(r'(?:src|srcset)="([^"]+)"', MD)
        self.assertEqual({ROOT / x for x in paths}, set((ROOT / "assets").iterdir()))
        for path in paths:
            self.assertTrue(path.startswith("./assets/"))
            self.assertTrue((ROOT / path).is_file(), path)
        for path in re.findall(r"\]\((\./[^)]+)\)", MD):
            self.assertTrue((ROOT / path).is_file(), path)

    def test_self_contained_svg_and_reduced_motion(self):
        for file in (ROOT / "assets").glob("*.svg"):
            raw = file.read_text(encoding="utf-8")
            tree = ET.fromstring(raw)
            self.assertIsNotNone(tree.find(NS + "title"))
            if file.stem.endswith("-still"):
                self.assertNotRegex(raw, r"@keyframes|animation|shine")
                self.assertEqual(len(tree.findall(f".//{NS}g/{NS}title")), 365)
            else:
                self.assertIn("prefers-reduced-motion", raw)
            self.assertNotRegex(raw, r'<(?:script|foreignObject)\b|url\(["\x27]?https?:')
            images = tree.findall(".//" + NS + "image")
            if file.name.startswith("identity"):
                self.assertEqual(len(images), 3)
            for layer in images:
                payload = layer.get("href")
                self.assertTrue(payload.startswith("data:image/webp;base64,"))
                self.assertEqual(
                    base64.b64decode(payload.split(",")[1], validate=True)[8:12], b"WEBP"
                )

    def test_webp_headers_and_budget(self):
        for suffix in ("", "-mobile"):
            files = [
                ROOT / "assets" / (name + suffix + ".webp")
                for name in ["scada", "books", "loan", "market", "identity"]
            ]
            for f in files:
                data = f.read_bytes()
                self.assertEqual(data[:4] + data[8:12], b"RIFFWEBP")
                self.assertEqual(int.from_bytes(data[4:8], "little") + 8, len(data))
            selected = files[:-1] + [
                ROOT / "assets" / (key + suffix + ".svg") for key in ("identity", "activity")
            ]
            self.assertLess(sum(f.stat().st_size for f in selected), 2_000_000)

    def test_destinations(self):
        for link in re.findall(r'https?://[^")\s]+', MD):
            self.assertTrue(
                link.startswith(
                    (
                        f"https://github.com/{OWNER}/",
                        f"https://github.com/{OWNER}?",
                        "https://www.linkedin.com/in/noureldenelhakiem/",
                    )
                )
            )
        self.assertNotRegex(MD, "<script|<iframe|<style|<video")


if __name__ == "__main__":
    unittest.main()
