"""Capture the four submission views using an existing superuser account.

Install requirements/screenshots.txt and run playwright install chromium first.
Run the Django development server separately. Password is prompted, never saved.
"""

import argparse
from getpass import getpass
from pathlib import Path

from playwright.sync_api import sync_playwright

SCREENSHOT_DIR = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
VIEWPORT = {"width": 1600, "height": 1100}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    password = getpass("Admin password: ")
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        page.goto(f"{args.url}/admin/login/")
        page.locator("#id_username").fill(args.email)
        page.locator("#id_password").fill(password)
        page.locator('button[type="submit"], input[type="submit"]').first.click()
        page.wait_for_url(f"{args.url}/admin/")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "dashboard.png"), full_page=True)
        page.goto(f"{args.url}/admin/blog/post/")
        page.get_by_text("Filters", exact=True).first.click()
        page.wait_for_load_state("networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "post-list.png"), full_page=True)
        page.locator('a[href$="/change/"]').first.click()
        page.wait_for_load_state("networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "post-edit.png"), full_page=True)
        page.goto(f"{args.url}/admin/auths/user/")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=str(SCREENSHOT_DIR / "user-list.png"), full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
