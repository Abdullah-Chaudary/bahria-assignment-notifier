"""Temporary verification: runs the real login + scrape, prints counts only.

No notifications, no state files, no personal text.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright

from src.config import validate
from src.scraper import create_browser, login, fetch_assignments


def main():
    errors = validate()
    if errors:
        print("[CONFIG ERROR]", errors)
        sys.exit(1)

    with sync_playwright() as p:
        context = create_browser(p)
        page = context.new_page()
        page.set_default_timeout(60000)

        if not login(page):
            print("[VERIFY] login failed")
            sys.exit(1)

        print("[VERIFY] final url:", page.url)
        deadlines = fetch_assignments(page)

        print("[VERIFY] subject dropdown options:",
              page.evaluate("() => document.querySelectorAll('#courseId option').length"))
        print("[VERIFY] assignments parsed:", len(deadlines))
        print("[VERIFY] subjects with assignments:", len({d['subject'] for d in deadlines}))
        for d in deadlines[:3]:
            print("[VERIFY] sample:", d["assignment_number"], "|", d["subject"],
                  "|", d["deadline_text"], "| submitted:", d["submitted"])

        context.close()


if __name__ == "__main__":
    main()
