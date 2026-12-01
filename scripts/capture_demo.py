"""Capture the actual localhost replay UI; browser requests stay on localhost."""

import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

from adalat_agent.data.io import sha256_file, write_json


def main():
    root = Path.cwd()
    output = root / "docs/images"
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1200}, device_scale_factor=1)
        page.route(
            "**/*",
            lambda route: (
                route.continue_()
                if route.request.url.startswith(("http://127.0.0.1:7861/", "data:", "blob:"))
                else route.abort()
            ),
        )
        page.goto("http://127.0.0.1:7861/", wait_until="networkidle")
        page.get_by_text("Saved dev replay", exact=False).first.wait_for()
        page.screenshot(path=str(output / "demo_answer.png"), full_page=True)
        # Exercise the actual visible dropdown and Replay button.
        dropdown = page.get_by_role("combobox").first
        dropdown.click()
        dropdown.fill("Did the Supreme Court issue any new guidelines")
        page.get_by_role(
            "option", name=re.compile("Did the Supreme Court issue any new guidelines")
        ).click()
        page.get_by_role("button", name="Replay saved answer").click()
        try:
            page.wait_for_function(
                "Array.from(document.querySelectorAll('textarea')).some("
                "e => e.value.includes('Abstention reason:'))"
            )
        except Exception:
            print(page.locator("body").inner_text()[-3000:])
            print(page.locator("textarea").evaluate_all("es => es.map(e => e.value)"))
            raise
        page.wait_for_function("!document.body.innerText.includes('processing |')")
        page.get_by_role("heading", name="Adalat Agent", exact=True).click()
        page.keyboard.press("Escape")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(1000)  # Let Gradio's dropdown closing animation settle.
        page.screenshot(path=str(output / "demo_abstention.png"), full_page=True)
        browser.close()
    manifest = {
        "capture": "Actual Gradio saved-dev replay UI; Playwright Chromium; localhost only",
        "viewport": {"width": 1440, "height": 1200},
        "episodes": {
            "demo_answer.png": "dev:S4:seed-006-single_document_fact-1",
            "demo_abstention.png": "dev:S4:seed-039-unanswerable-1",
        },
        "release_input_manifest_sha256": sha256_file(root / "results/release/inputs/manifest.json"),
        "files": {p.name: sha256_file(p) for p in sorted(output.glob("demo_*.png"))},
    }
    write_json(output / "screenshots.json", manifest)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
