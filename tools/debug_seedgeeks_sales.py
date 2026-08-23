from pathlib import Path

from providers.scrapedo import ScrapeDoProvider


def main():
    url = "https://www.etsy.com/shop/SeedGeeks"

    provider = ScrapeDoProvider()

    print("Fetching:", url)

    html = provider.get(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 "
                "(Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 "
                "(KHTML, like Gecko) "
                "Chrome/151.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
        session_id="seedgeeks_sales_debug",
    )

    if not html:
        raise RuntimeError(
            "ScrapeDo returned no HTML"
        )

    path = Path(
        "tools/seedgeeks_shop_debug.html"
    )

    path.write_text(
        html,
        encoding="utf-8",
    )

    print()
    print("HTTP fetch succeeded.")
    print("HTML length:", len(html))
    print("Saved:", path)


if __name__ == "__main__":
    main()