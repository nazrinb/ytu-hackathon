"""Smoke test for Sixdot.

Opens index.html in headless Chromium at desktop and phone widths, walks
through a full lesson with the keyboard, visits every view, checks for
script errors and sideways scrolling, and saves screenshots.

    pip install -r requirements-dev.txt
    python -m playwright install chromium
    python tests/smoke_test.py
"""
import asyncio
import pathlib
import sys

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "index.html").as_uri()
SHOTS = ROOT / "docs" / "screenshots"

SIZES = [(1280, 900, "desktop"), (390, 900, "phone")]


async def run():
    SHOTS.mkdir(parents=True, exist_ok=True)
    failures = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for width, height, name in SIZES:
            for scheme in ("light", "dark"):
                errors = []
                page = await browser.new_page(
                    viewport={"width": width, "height": height}, color_scheme=scheme
                )
                page.on("pageerror", lambda e: errors.append(str(e)))
                await page.goto(PAGE)
                await page.wait_for_timeout(500)
                tag = f"{name}-{scheme}"
                await page.screenshot(path=str(SHOTS / f"home-{tag}.png"))

                # Lessons: start braille, answer every question with the keyboard
                await page.keyboard.press("l")
                await page.click("#courses [data-start=braille]")
                await page.wait_for_timeout(200)
                await page.keyboard.press("1")
                await page.wait_for_timeout(200)
                await page.screenshot(path=str(SHOTS / f"lesson-{tag}.png"))
                for _ in range(6):
                    await page.keyboard.press("n")
                    await page.wait_for_timeout(80)
                    await page.keyboard.press("2")
                    await page.wait_for_timeout(80)
                if await page.locator("#pl-sum").is_hidden():
                    failures.append(f"{tag}: lesson did not reach the results screen")
                await page.screenshot(path=str(SHOTS / f"results-{tag}.png"))

                # Every other view
                for key, view in [("p", "progress"), ("t", "tutor"), ("d", "device"), ("a", "access")]:
                    await page.keyboard.press(key)
                    await page.wait_for_timeout(200)
                    if view == "device":
                        await page.click("#b-dev")
                        await page.click(".slab .keys [data-k='1']")
                        await page.wait_for_timeout(150)
                    if await page.locator(f"#v-{view}").is_hidden():
                        failures.append(f"{tag}: view {view} did not open")
                    await page.screenshot(path=str(SHOTS / f"{view}-{tag}.png"), full_page=True)

                width_now = await page.evaluate("document.documentElement.scrollWidth")
                if width_now > width:
                    failures.append(f"{tag}: page scrolls sideways ({width_now}px > {width}px)")
                failures += [f"{tag}: script error: {e}" for e in errors]
                await page.close()
        await browser.close()

    if failures:
        print("FAILED")
        for f in failures:
            print(" -", f)
        sys.exit(1)
    print(f"OK - screenshots in {SHOTS.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(run())
