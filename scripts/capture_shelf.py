#!/usr/bin/env python3
"""Capture a preview picture for every shelf row on the home page that has none.

The home page shows each reader, paper, map and study as a picture of the real
thing. A row that already has a picture in the portfolio index (a plate or a
poster) keeps it. For the rest this opens the live page in a dark 1280 by 720
window, or renders the first page of a PDF, and writes

    assets/front/shelf/<name>-640.webp and <name>-1280.webp

where <name> is the row's key with every other character turned into a hyphen
(`map:pcp` becomes `map-pcp`, a library entry `lib-pcp`, a project `work-<slug>`).
scripts/shelves.py picks the files up by that name. Needs Playwright, Pillow and,
for PDFs, pdftoppm. Run it again with names to refresh those rows only.

A plain capture of the top of a page is rarely its best picture. A row can have a
recipe in scripts/shelf_recipes/*.json that frames the best part of it: a smaller
window (so the words are readable at card size), clicks that open the state worth
showing, and the element or box to cut out. A recipe wins over the index's picture.

    {"lib-pcp": {"url": "https://wcook04.github.io/library/pcp/", "width": 1000, "height": 563,
                 "steps": [{"click": "text=Theorem 1.1"}, {"wait": 800}, {"eval": "window.scrollTo(0, 200)"},
                           {"hide": ".tour, .toast"}],
                 "clip": [0, 0, 1000, 563]}}

Steps: click (a Playwright selector), wait (ms), eval (JavaScript), hide (CSS selector),
key (a key name), hover (selector). Cut out with "clip" [x, y, w, h] in CSS px or
"element" (a selector; its box is widened to 16:9). "scheme" is dark unless "light".

    python3 scripts/capture_shelf.py            # every row without a picture
    python3 scripts/capture_shelf.py lib-pcp    # one row, again
    python3 scripts/capture_shelf.py --list
"""
from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "front" / "shelf"
HOME = "https://wcook04.github.io"
BONE = (248, 240, 226)


def name_of(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")


def wanted(index: dict) -> list[tuple[str, str]]:
    """(name, address) for each shelf row the index gives no picture."""
    browse, lib, dest, work = index["browse"], index["library"], index["destinations"], index["work"]
    has_reader = {d["library_id"] for d in dest.values() if d.get("library_id") and d["kind"] == "reader" and d.get("picture")}
    rows = [("lib-" + k, lib[k]["href"]) for k in browse["readers"] + browse["papers"] if k not in has_reader]
    rows += [(k, dest[k]["href"]) for k in browse["maps"] + browse["tools"] + browse["collections"] + browse["studies"] + browse["publications"]
             if not dest[k].get("picture")]
    rows += [("work-" + s, work[s]["first"].get("href") or work[s]["href"]) for s in browse["projects"] if not work[s].get("tile_poster")]
    return [(name_of(k), href if href.startswith("http") else HOME + href) for k, href in rows]


def recipes() -> dict:
    out = {}
    for path in sorted((ROOT / "scripts" / "shelf_recipes").glob("*.json")):
        out.update(json.loads(path.read_text(encoding="utf-8")))
    return out


def follow(browser, recipe: dict):
    """Open the page, run the recipe's steps and cut out its picture at twice the window's density."""
    from PIL import Image
    width, height = recipe.get("width", 1000), recipe.get("height", 563)
    context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                                  color_scheme=recipe.get("scheme", "dark"), reduced_motion="reduce")
    page = context.new_page()
    page.goto(recipe["url"], wait_until="networkidle", timeout=45000)
    page.wait_for_timeout(recipe.get("settle", 2000))
    for step in recipe.get("steps", []):
        if "click" in step:
            page.locator(step["click"]).first.click(timeout=8000)
        elif "hover" in step:
            page.locator(step["hover"]).first.hover(timeout=8000)
        elif "key" in step:
            page.keyboard.press(step["key"])
        elif "eval" in step:
            page.evaluate(step["eval"])
        elif "hide" in step:
            page.add_style_tag(content=step["hide"] + " { visibility: hidden !important; }")
        page.wait_for_timeout(step.get("wait", 350))
    clip = None
    if recipe.get("element"):
        box = page.locator(recipe["element"]).first.bounding_box()
        w, h = box["width"], box["height"]
        if w / h < 16 / 9:   # too tall: keep the top
            h = w * 9 / 16
        else:                # too wide: keep the middle
            box["x"] += (w - h * 16 / 9) / 2
            w = h * 16 / 9
        clip = {"x": box["x"], "y": box["y"], "width": w, "height": h}
    elif recipe.get("clip"):
        x, y, w, h = recipe["clip"]
        clip = {"x": x, "y": y, "width": w, "height": h}
    shot = page.screenshot(clip=clip) if clip else page.screenshot()
    context.close()
    image = Image.open(io.BytesIO(shot)).convert("RGB")
    target = round(image.width * 9 / 16)
    if abs(image.height - target) > 2:
        image = image.crop((0, 0, image.width, min(image.height, target)))
    return image.resize((1280, 720))


def save(image, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for width in (1280, 640):
        sized = image if image.width == width else image.resize((width, round(image.height * width / image.width)))
        sized.save(OUT / f"{name}-{width}.webp", "WEBP", quality=82, method=6)


def pdf_page(url: str):
    """The top of a PDF's first page, on the page's bone colour, cut to 16:9."""
    from PIL import Image
    raw = re.sub(r"^https://github\.com/([^/]+/[^/]+)/blob/", r"https://raw.githubusercontent.com/\1/", url)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "paper.pdf"
        with urllib.request.urlopen(urllib.request.Request(raw, headers={"User-Agent": "capture-shelf"})) as response:
            pdf.write_bytes(response.read())
        subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-r", "170", "-png", str(pdf), str(Path(tmp) / "p")], check=True)
        page = Image.open(next(Path(tmp).glob("p*.png"))).convert("RGB")
    # Trim the white margins a little so the title fills the card, then tint white to bone.
    margin = round(page.width * 0.09)
    page = page.crop((margin, round(margin * 0.75), page.width - margin, page.height))
    page = page.resize((1280, round(page.height * 1280 / page.width)))
    page = page.crop((0, 0, 1280, 720))
    tint = Image.new("RGB", page.size, BONE)
    from PIL import ImageChops
    return ImageChops.multiply(page, tint)


def main(argv: list[str]) -> int:
    index = json.loads((ROOT / "portfolio.json").read_text(encoding="utf-8"))
    rows = wanted(index)
    book = recipes()
    rows += [(name, recipe["url"]) for name, recipe in book.items() if name not in {r[0] for r in rows}]
    if "--list" in argv:
        for name, href in rows:
            print(name, href)
        return 0
    only = [a for a in argv if not a.startswith("-")]
    rows = [r for r in rows if (r[0] in only if only else not (OUT / f"{r[0]}-640.webp").is_file())]
    from PIL import Image
    from playwright.sync_api import sync_playwright
    failed = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1280, "height": 720}, color_scheme="dark", reduced_motion="reduce")
        for name, href in rows:
            try:
                if name in book:
                    image = follow(browser, book[name])
                elif href.split("#")[0].split("?")[0].endswith(".pdf"):
                    image = pdf_page(href)
                else:
                    page = context.new_page()
                    page.goto(href, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2500)
                    skip = page.get_by_text("Skip", exact=True)   # a first-visit tour covers the page it introduces
                    if skip.count():
                        skip.first.click()
                        page.wait_for_timeout(400)
                    readme = page.query_selector("article.markdown-body") if "github.com" in href else None
                    if readme:
                        # A repository is shown by the top of its own README, not GitHub's page frame.
                        readme.scroll_into_view_if_needed()
                        shot = readme.screenshot()
                        whole = Image.open(io.BytesIO(shot)).convert("RGB")
                        whole = whole.crop((0, 0, whole.width, min(whole.height, round(whole.width * 9 / 16))))
                        buffer = io.BytesIO()
                        whole.save(buffer, "PNG")
                        shot = buffer.getvalue()
                    else:
                        shot = page.screenshot()
                    page.close()
                    image = Image.open(io.BytesIO(shot)).convert("RGB")
                    if image.width != 1280:
                        image = image.resize((1280, round(image.height * 1280 / image.width))).crop((0, 0, 1280, 720))
                save(image, name)
                print("captured", name)
            except Exception as error:  # one page failing must not lose the others
                failed.append(name)
                print("FAILED", name, href, error)
        browser.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
