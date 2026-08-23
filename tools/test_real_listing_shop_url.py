from providers.scrapedo import ScrapeDoProvider
from parsers.etsy_listing import EtsyListingParser


def main():
    url = (
        "https://www.etsy.com/listing/264826072"
    )

    provider = ScrapeDoProvider()
    parser = EtsyListingParser()

    print("Requesting:", url)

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
            "Accept-Language": (
                "en-US,en;q=0.9"
            ),
        },
        session_id="listing_shop_url_test",
    )

    if not html:
        raise RuntimeError(
            "ScrapeDo returned no HTML"
        )

    result = parser.parse(html)

    print()
    print(
        "========== REAL LISTING TEST =========="
    )
    print("Title:", result.get("title"))
    print("Shop:", result.get("shop"))
    print("Shop URL:", result.get("shop_url"))
    print("Rating:", result.get("rating"))
    print("Reviews:", result.get("review_count"))
    print("Listing URL:", url)
    print(
        "========================================"
    )


if __name__ == "__main__":
    main()