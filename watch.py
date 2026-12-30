import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

URL = "https://fiskalche.pages.dev/"
STATE_FILE = Path("state.json")
NTFY_TOPIC = os.environ["NTFY_TOPIC"]


def notify(title: str, message: str) -> None:
    req = Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": "high"},
        method="POST",
    )
    with urlopen(req, timeout=15):
        pass


def get_page_hash() -> tuple[str, int]:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="networkidle", timeout=30000)
        section_text = page.evaluate(
            """() => {
                const body = document.body.innerText || "";
                const start = body.indexOf("Сметки за скенирање");
                if (start === -1) return "";
                const end = body.indexOf("Сметки што ги остави ти", start);
                return (end === -1 ? body.slice(start) : body.slice(start, end)).trim();
            }"""
        )
        card_count = page.locator("button, [role='button'], article").count()
        browser.close()

    normalized = "\n".join(line.strip() for line in section_text.splitlines() if line.strip())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest(), card_count


def main() -> None:
    prev_hash = None
    if STATE_FILE.exists():
        prev_hash = json.loads(STATE_FILE.read_text(encoding="utf-8")).get("hash")

    curr_hash, card_count = get_page_hash()

    if prev_hash is not None and curr_hash != prev_hash:
        notify(
            "Fiskalche: New Receipt!",
            f"Something changed in Сметки за скенирање (buttons/cards: {card_count}). Open: {URL}",
        )

    STATE_FILE.write_text(json.dumps({"hash": curr_hash}), encoding="utf-8")


if __name__ == "__main__":
    main()
