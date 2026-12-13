"""Export the matching optional NE mark. This file is independent of the remote avatar."""

import os
from pathlib import Path

from draw import CYAN, base, circle, dial, doc, ne
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
out = root / "renders" / "mark"
out.mkdir(exist_ok=True, parents=True)
art = base(1024, 1024, CYAN, 585, 470, 716, True)
art += circle(512, 512, 473, "#6796bc", 0.52, "none", 2)
art += dial(512, 512, 455, "#8db9db", 0.82)
art += circle(512, 512, 438, CYAN, 0.76, "122 566", 5)
art += ne(161.6, 348.8, 4.8).replace("#f2f8fe", "url(#face)")
source = out / "NE-Avatar.svg"
source.write_text(doc("NE — Titanium Engineering", 1024, 1024, art), encoding="utf-8")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("BROWSER"))
    page = browser.new_page(viewport={"width": 1024, "height": 1024})
    page.goto(source.as_uri())
    page.screenshot(path=out / "NE-Avatar.png")
    browser.close()
