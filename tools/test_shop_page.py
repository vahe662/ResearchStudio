from bs4 import BeautifulSoup
import re

from providers.scrapedo import ScrapeDoProvider


def main():
    url = "https://www.etsy.com/shop/TipsyGoatSoapCompany"

    provider = ScrapeDoProvider()

    print("Requesting shop page through ScrapeDo:")
    print(url)
    print()

    html = provider.get(

        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/151.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
        session_id="shop_test",
    )
    if html:
        debug_path = "tools/shop_page_debug.html"

        with open(debug_path, "w", encoding="utf-8") as f:
            f.write(html)

        print()
        print("Saved shop page HTML to:", debug_path)

    print("HTML LENGTH:", len(html) if html else 0)

    if not html:
        print("NO HTML RETURNED")
        return

    soup = BeautifulSoup(html, "html.parser")

    print()
    print("========== TITLE ==========")

    if soup.title:
        print(soup.title.get_text(" ", strip=True))
    else:
        print("NONE")

    print()
    print("========== REVIEW TEXT ==========")

    review_matches = soup.find_all(
        string=re.compile(r"review", re.IGNORECASE)
    )

    seen = set()

    for text in review_matches[:100]:
        cleaned = " ".join(text.split())

        if not cleaned or cleaned in seen:
            continue

        seen.add(cleaned)

        print(repr(cleaned[:500]))

    print()
    print("========== SHOP LINKS ==========")

    links = soup.select("a[href*='/shop/']")

    seen = set()

    for link in links[:50]:
        href = link.get("href", "")
        text = " ".join(link.get_text(" ", strip=True).split())

        key = (href, text)

        if key in seen:
            continue

        seen.add(key)

        print("TEXT:", repr(text))
        print("HREF:", href)
        print()

    print()
    print("========== POSSIBLE REVIEW NUMBERS ==========")

    # Look through visible text for numbers near the word review.
    for text in review_matches[:100]:
        cleaned = " ".join(text.split())

        numbers = re.findall(
            r"\b\d[\d,]*(?:\.\d+)?[kK]?\b",
            cleaned,
        )

        if numbers:
            print(
                "TEXT:",
                repr(cleaned[:500]),
                " NUMBERS:",
                numbers,
            )

    print()
    print("========== DONE ==========")


if __name__ == "__main__":
    main()