"""Refresh strictly public activity. Standard library only, no widgets or profile token."""

import argparse
import collections
import json
import os
import re
import time
from datetime import UTC, date, datetime, timedelta
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

OWNER = "Nourelden-Elhakiem"
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "activity.json"
CAL = f"https://github.com/users/{OWNER}/contributions"
BASE = "https://api.github.com"
START, END = "<!-- activity:start -->", "<!-- activity:end -->"
DAY = timedelta(days=1)


class Calendar(HTMLParser):
    """GitHub exposes exact counts in accessible tooltips. Ignore color buckets."""

    def __init__(self):
        super().__init__()
        self.days = {}
        self.labels = {}
        self.key = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and "data-date" in a:
            if a["id"] in self.days:
                raise ValueError("Duplicate calendar cell")
            self.days[a["id"]] = a["data-date"]
        if tag == "tool-tip" and "for" in a:
            self.key = a["for"]
        if tag == "h2" and a.get("id") == "js-contribution-activity-description":
            self.key = "heading"

    def handle_data(self, s):
        if self.key:
            self.labels[self.key] = self.labels.get(self.key, "") + s

    def handle_endtag(self, tag):
        if tag in ("tool-tip", "h2"):
            self.key = None

    def counts(self):
        counts = {}
        for key, d in self.days.items():
            m = re.match(r"\s*(No|[\d,]+) contributions? on ", self.labels[key])
            if not m or d in counts:
                raise ValueError("Missing or conflicting daily data")
            counts[d] = 0 if m[1] == "No" else int(m[1].replace(",", ""))
        total = re.search(r"(No|[\d,]+)\s+contributions?\b", self.labels["heading"])
        if not total:
            raise ValueError("No contribution total")
        value = 0 if total[1] == "No" else int(total[1].replace(",", ""))
        if sum(counts.values()) != value:
            raise ValueError("Calendar total disagrees with daily counts")
        # GitHub may include leading cells to align its first week.
        if not 365 <= len(counts) <= 372:
            raise ValueError("Incomplete calendar")
        return dict(sorted(counts.items())[-365:])


def read(url):
    headers = {"Accept-Language": "en-US", "User-Agent": "Nourelden-Elhakiem-profile"}
    if url.startswith(BASE + "/"):
        headers.update(
            {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        )
        if os.getenv("GH_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    for n in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=24) as f:
                return f.read().decode("utf-8")
        except (URLError, TimeoutError):
            if n == 2:
                raise
            time.sleep(3 * (n + 1))


def pull():
    cal = Calendar()
    cal.feed(read(CAL))
    cal.close()
    counts = cal.counts()
    today = datetime.now(UTC).date()
    if not today - DAY <= date.fromisoformat(max(counts)) <= today + DAY:
        raise ValueError("Stale public calendar")
    projects = {}
    page = 1
    while True:
        rows = json.loads(read(f"{BASE}/users/{OWNER}/repos?per_page=100&page={page}&type=owner"))
        if not isinstance(rows, list):
            raise TypeError("Invalid repository response")
        for r in rows:
            name = r["name"]
            if r["private"] or r["fork"] or name.casefold() == OWNER.casefold():
                continue
            if r["owner"]["login"].casefold() != OWNER.casefold():
                raise ValueError("Unexpected repository owner")
            projects[name] = json.loads(
                read(f"{BASE}/repos/{OWNER}/{quote(name, safe='')}/languages")
            )
        if len(rows) < 100:
            break
        page += 1
    return {"daily": counts, "languages": projects}


def validate(data):
    counts = data["daily"]
    if len(counts) != 365:
        raise ValueError("Missing calendar days")
    days = sorted(date.fromisoformat(d) for d in counts)
    if (days[-1] - days[0]).days + 1 != len(days):
        raise ValueError("Discontinuous calendar")
    if any(type(v) != int or v < 0 for v in counts.values()):
        raise ValueError("Invalid daily count")
    projects = data["languages"]
    if not projects or any(
        n.lower() == OWNER.lower() or not re.fullmatch(r"[\w.-]+", n) for n in projects
    ):
        raise ValueError("Invalid repository list")
    for row in projects.values():
        if not isinstance(row, dict) or any(
            type(v) != int or v < 0 or not re.fullmatch(r"[\w+#. ()'/-]+", k)
            for k, v in row.items()
        ):
            raise ValueError("Invalid language data")


def facts(data):
    days = sorted(data["daily"].items())
    dates = [date.fromisoformat(d) for d, v in days]
    values = [v for d, v in days]
    return dates, values, sum(values), sum(bool(v) for v in values), len(data["languages"])


def period(dates):
    return f"{dates[0]:%d %b %Y} – {dates[-1]:%d %b %Y}"


def summary(data):
    dates, _, total, active, n = facts(data)
    return f"{period(dates)}. {total:,} GitHub contributions on {active} days. {n} public project repositories excluding forks and this profile."


def txt(x, y, s, size, c="#d4e4f4", weight=400, anchor="start", mono=True):
    f = "ui-monospace,Consolas,monospace" if mono else "Arial,Helvetica,sans-serif"
    return f'<text x="{x}" y="{y}" font-family="{f}" font-weight="{weight}" font-size="{size}" fill="{c}" text-anchor="{anchor}">{escape(str(s))}</text>'


def polygon(points, color, attrs=""):
    coords = " ".join(f"{x:g},{y:g}" for x, y in points)
    return f'<polygon points="{coords}" fill="{color}" {attrs}/>'


def terrain(dates, values, x0, y0, dx, dy, rise, step, unit, maximum, compact, offset=0):
    # One row per week in a shallow oblique projection. Paint back to front.
    parts = []
    rows = []
    for i, (d, value) in enumerate(zip(dates, values)):
        week, day = divmod(i, 7)
        x = x0 + week * dx - day * step
        y = y0 + day * dy + week * rise
        a, b = dx - 2, step - 2
        h = round(value * unit, 1)
        corners = [(x, y), (x + a, y + rise), (x + a - b, y + dy + rise - 2), (x - b, y + dy - 2)]
        top = [(u, v - h) for u, v in corners]
        color = (
            "#213b54"
            if not value
            else "#ffbf76"
            if value == maximum
            else "#7aebff"
            if value >= maximum * 0.4
            else "#66c6ed"
        )
        token = f"<g><title>{d.isoformat()} · {value}</title>"
        if value:
            for j, fill in (
                (1, "#8b5730" if value == maximum else "#126192"),
                (2, "#dfa563" if value == maximum else "url(#wall)"),
            ):
                token += polygon([top[j], top[j + 1], corners[j + 1], corners[j]], fill)
        token += polygon(top, color, 'stroke="#91cefd" stroke-width=".35" stroke-opacity=".4"')
        if value:
            token += polygon(
                top,
                "#fff",
                f'class="shine" style="animation-delay:{((week + offset) * 0.130):.3f}s"',
            )
        rows.append((y, token + "</g>"))
    parts.extend(token for _, token in sorted(rows))
    for k in range((len(dates) + 6) // 7):
        # A timing tick at the foot of the week, outside the data marks.
        x = x0 + k * dx - 6 * step
        y = y0 + 7 * dy + k * rise + 5
        parts.append(
            f'<path d="M{x} {y}l{dx - 2} {rise}" stroke="#81edff" stroke-width="4" class="shine" style="animation-delay:{(k + offset) * 0.13:.3f}s"/>'
        )
    for i in range(0, len(dates), 7):
        d = dates[i]
        if d.day <= 7:
            k = i // 7
            x = x0 + k * dx - 6 * step
            y = y0 + 7 * dy + k * rise + 32
            parts.append(
                txt(
                    x,
                    y,
                    d.strftime("%b").upper(),
                    19 if not compact else 21,
                    "#a9c3db",
                    anchor="middle",
                )
            )
    return "".join(parts)


def chart(data, mobile=False):
    dates, values, total, active, n = facts(data)
    w, h = (800, 921) if mobile else (1440, 596)
    peak = max(values)
    unit = (107 if mobile else 133) / max(peak, 1)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img"><title>{summary(data)}</title>',
        """<defs>
    <linearGradient id="bg" x2="1" y2=".2"><stop stop-color="#0a1524"/><stop offset="1" stop-color="#102740"/></linearGradient>
    <linearGradient id="wall" x2="0" y2="1"><stop stop-color="#61d8fc"/><stop offset="1" stop-color="#1c709e"/></linearGradient>
    <pattern id="grid" patternUnits="userSpaceOnUse" width="32" height="32"><circle cx="3" cy="3" r="1.2" fill="#79b7d8" opacity=".23"/></pattern>
    <style>.shine{opacity:0}@keyframes pass{0%,10%,100%{opacity:0}3%{opacity:.78}}@media(prefers-reduced-motion:no-preference){.shine{animation:pass 8s ease-in-out infinite}}</style></defs>
    <rect width="100%" height="100%" fill="url(#bg)"/><rect width="100%" height="100%" fill="url(#grid)"/>""",
    ]
    margin = 45 if mobile else 64
    svg.extend(
        [
            txt(
                margin, 57, "GITHUB  /  ACTIVITY" if not mobile else "ACTIVITY", 24, "#7adeff", 600
            ),
            txt(w - margin, 57, period(dates).upper(), 23, "#c2d9e8", anchor="end"),
        ]
    )
    for i, (k, v) in enumerate(
        [("Contributions", f"{total:,}"), ("Active days", active), ("Public projects", n)]
    ):
        x = margin + i * (247 if mobile else 461)
        if mobile:
            svg.append(txt(x, 142, v, 65, "#f2f8ff", 700, mono=False))
            svg.append(txt(x, 181, k, 26, "#c9deef", mono=False))
        else:
            svg.append(txt(x, 159, v, 76, "#f2f8ff", 700, mono=False))
            svg.append(txt(x + len(str(v)) * 43 + 22, 155, k, 32, "#c9deef", mono=False))
    if not mobile:
        svg.append(terrain(dates, values, 164, 318, 23, 13, 1, 14, unit, peak, False))
    else:
        for start, y in [(0, 341), (182, 655)]:
            svg.append(
                terrain(
                    dates[start : start + 182 if not start else None],
                    values[start : start + 182 if not start else None],
                    119,
                    y,
                    24,
                    15,
                    1,
                    12,
                    unit,
                    peak,
                    True,
                    start // 7,
                )
            )
    svg.append(f'<path d="M{margin} {h - 79}H{w - margin}" stroke="#35516c"/>')
    svg.append(
        txt(
            margin,
            h - 33,
            "1 CELL = 1 DAY" if mobile else "ONE CELL PER DAY   /   HEIGHT SHOWS CONTRIBUTIONS",
            22,
            "#bbd1e4",
        )
    )
    if peak:
        tag = "PEAK" if mobile else "HIGHEST DAILY COUNT"
        svg.append(txt(w - margin, h - 33, f"{tag}   {peak:,}", 23, "#ffbf76", anchor="end"))
    svg.append("</svg>\n")
    return "".join(svg)


def still(data, mobile=False):
    # A separate resource avoids relying on propagation of media features into SVG images.
    source = chart(data, mobile)
    source = re.sub(r"<style>.*?</style>", "", source, flags=re.DOTALL)
    return re.sub(r'<(?:polygon|path) [^>]*class="shine"[^>]*/>', "", source)


def section(data):
    n = len(data["languages"])
    by_lang = collections.Counter()
    for row in data["languages"].values():
        by_lang.update(k for k, count in row.items() if count)
    langs = sorted(by_lang.items(), key=lambda p: (-p[1], p[0].lower()))
    lines = [
        START,
        "<picture>",
        '  <source media="(max-width: 680px) and (prefers-reduced-motion: reduce)" srcset="./assets/activity-mobile-still.svg">',
        '  <source media="(max-width: 680px)" srcset="./assets/activity-mobile.svg">',
        '  <source media="(prefers-reduced-motion: reduce)" srcset="./assets/activity-still.svg">',
        f'  <img src="./assets/activity.svg" width="100%" alt="{escape(summary(data))}">',
        "</picture>",
        "",
        "<details>",
        "<summary>Activity totals and languages by repository</summary>",
        "",
        summary(data),
        "",
        "Each cell represents a day. Taller columns mean more contributions. Amber marks the busiest days. The calendar includes all contribution types visible on my public profile.",
        "",
        "| Language or file type | Projects containing it |",
        "| --- | ---: |",
    ]
    lines.extend(f"| {k} | {count} of {n} |" for k, count in langs)
    lines += [
        "",
        "A project can appear in several rows. Counts use GitHub’s language breakdown for each public project, including archived projects.",
        "",
        "[Daily counts and language bytes](./data/activity.json) · [How this profile is built](./docs/engineering.md)",
        "",
        "</details>",
        END,
    ]
    return "\n".join(lines)


def outputs(data):
    validate(data)
    readme = ROOT / "README.md"
    md = readme.read_text("utf-8")
    if md.count(START) != 1 or md.count(END) != 1 or md.index(START) > md.index(END):
        raise ValueError("Expected a single activity section")
    return {
        DATA: json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        ROOT / "assets/activity.svg": chart(data),
        ROOT / "assets/activity-still.svg": still(data),
        ROOT / "assets/activity-mobile-still.svg": still(data, True),
        ROOT / "assets/activity-mobile.svg": chart(data, True),
        readme: md.split(START)[0] + section(data) + md.split(END)[1],
    }


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "--refresh", action="store_true", help="fetch GitHub instead of rendering saved data"
    )
    cli.add_argument("--check", action="store_true", help="check for drift without writing")
    opts = cli.parse_args()
    data = pull() if opts.refresh else json.loads(DATA.read_text("utf-8"))
    files = outputs(data)
    for path, content in files.items():
        if opts.check:
            if not path.exists() or path.read_text("utf-8") != content:
                raise SystemExit(f"Drift in {path.name}")
        else:
            path.write_text(content, encoding="utf-8", newline="\n")
    print(summary(data))


if __name__ == "__main__":
    main()
