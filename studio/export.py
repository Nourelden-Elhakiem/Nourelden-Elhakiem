"""Bake high-resolution stills with Chromium. BROWSER can override the executable."""

import io
import os
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
assets = root.parent / "assets"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("BROWSER"), args=["--no-sandbox"])
    page = browser.new_page(
        viewport={"width": 1600, "height": 1250}, reduced_motion="reduce", device_scale_factor=1.5
    )
    for file in [*sorted((root / "renders").glob("*.svg")), *sorted(assets.glob("identity*.svg"))]:
        page.goto(file.as_uri())
        page.wait_for_function("document.readyState=='complete'")
        raw = page.locator("svg").first.screenshot()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((1920, 1600), Image.Resampling.LANCZOS)
        im.save(assets / (file.stem + ".webp"), quality=94, method=5)
    browser.close()
