"""Optional offline 24 fps MP4 proofs. Requires Chromium and FFmpeg with libx264."""

import os
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "renders"
OUT.mkdir(exist_ok=True)
FPS = 24
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("BROWSER"))
    page = browser.new_page(
        viewport={"width": 1440, "height": 800},
        device_scale_factor=1,
        reduced_motion="no-preference",
    )
    for stem, duration, target, height in [
        ("identity", 9, "Titanium-Assembly", 734),
        ("activity", 8, "Activity-Scan", 596),
    ]:
        page.goto((ROOT.parent / "assets" / (stem + ".svg")).as_uri())
        page.wait_for_function("document.getAnimations().length>0")
        args = [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "image2pipe",
            "-vcodec",
            "png",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-threads",
            "4",
            "-preset",
            "fast",
            "-crf",
            "15",
            "-movflags",
            "+faststart",
            str(OUT / (target + ".mp4")),
        ]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as process:
            for frame in range(FPS * duration):
                page.evaluate(
                    "(t)=>document.getAnimations().forEach(a=>{a.pause(); a.currentTime=t})",
                    frame * 1000 / FPS,
                )
                process.stdin.write(
                    page.screenshot(clip={"x": 0, "y": 0, "width": 1440, "height": height})
                )
            process.stdin.close()
            if process.wait():
                raise RuntimeError("FFmpeg could not encode the preview")
    browser.close()
