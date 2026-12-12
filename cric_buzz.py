import re
import sys

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

URL = "https://www.cricbuzz.com/"

# Selector found by inspecting the page: every match card on the home page is a
# link. Live matches link to /live-cricket-stream/<id>/..., finished or upcoming
# ones to /live-cricket-scores/<id>/... . Matching "/live-cricket-" covers both,
# and the href is far more stable than auto-generated class names like "w-[316px]".
MATCH_CARD = "a[href*='/live-cricket-']"

# A card that actually shows a score contains text like
#   T20/ODI: "43-5 (9)"      Test: "379 & 185-4"
SCORE_PATTERN = re.compile(r"\d+-\d+|\d+\s*&|\d+\s*\(\d")

WAIT_MS = 30_000  # max time to wait for scores, NOT a fixed sleep


def main() -> int:
    headless = "--headless" in sys.argv

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.goto(URL, wait_until="domcontentloaded")

        # The site may refuse automated browsers (it often does in headless mode).
        if "access denied" in page.title().lower():
            print("Cricbuzz returned 'Access Denied' (bot protection). "
                  "Try running headed: python cricbuzz_score.py")
            browser.close()
            return 2

        # All match cards that contain a score.
        scored_cards = page.locator(MATCH_CARD).filter(has_text=SCORE_PATTERN)

        # Smart wait: returns the moment the first score is rendered by JavaScript,
        # or raises after WAIT_MS. No guessing with sleep(5).
        try:
            scored_cards.first.wait_for(state="visible", timeout=WAIT_MS)
        except PlaywrightTimeout:
            print("No match with a score right now (nothing live or recently finished).")
            page.screenshot(path="score.png")
            print("saved score.png")
            browser.close()
            return 0

        # Prefer a match that is LIVE; otherwise fall back to the latest result.
        live_cards = scored_cards.filter(has_text="LIVE")
        card = live_cards.first if live_cards.count() > 0 else scored_cards.first
        if live_cards.count() == 0:
            print("(No match is live right now, showing the latest result.)")

        # Clean up the card text: drop the "WATCH NOW"/"LIVE" badges and blank lines.
        lines = [ln.strip() for ln in card.inner_text().splitlines()]
        lines = [ln for ln in lines if ln and ln not in ("WATCH NOW", "LIVE")]
        print("\n".join(lines))

        card.scroll_into_view_if_needed()
        page.screenshot(path="score.png")
        print("\nsaved score.png")

        browser.close()
        return 0


if __name__ == "__main__":
    sys.exit(main())

