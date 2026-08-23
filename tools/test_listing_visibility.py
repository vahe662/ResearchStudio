import sqlite3

from database.database import DATABASE
from parsers.etsy_listing import EtsyListingParser
from providers.scrapedo import ScrapeDoProvider


def main():
    provider = ScrapeDoProvider()
    parser = EtsyListingParser()

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute(
            """
            SELECT
                listing_id,
                title,
                shop,
                listing_url
            FROM listings
            WHERE listing_url IS NOT NULL
              AND length(trim(listing_url)) > 0
            ORDER BY last_updated DESC
            LIMIT 10
            """
        ).fetchall()
    finally:
        connection.close()

    print()
    print("========== LISTING VISIBILITY TEST ==========")
    print("Listings selected:", len(rows))
    print()

    counts = {}

    for index, row in enumerate(rows, start=1):
        print(
            f"[{index}/{len(rows)}] "
            f"{row['title']}"
        )

        print(
            f"    Shop: {row['shop']}"
        )

        print(
            f"    URL: {row['listing_url']}"
        )

        status = "SEARCH_RECORD"

        try:
            html = provider.get(
                row["listing_url"],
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
                session_id="listing_visibility_test",
            )

            if not html:
                status = "RETRIEVAL_FAILED"
                print("    Status:", status)
                counts[status] = counts.get(status, 0) + 1
                print()
                continue

            status = "RETRIEVED"

            try:
                result = parser.parse(html)

                if result and result.get("title"):
                    status = "PARSER_SUCCESS"
                else:
                    status = "PARSER_PARTIAL"

                print(
                    "    Parsed title:",
                    result.get("title")
                    if result
                    else None,
                )

                print(
                    "    Parsed shop:",
                    result.get("shop")
                    if result
                    else None,
                )

                print(
                    "    Shop URL:",
                    result.get("shop_url")
                    if result
                    else None,
                )

            except Exception as exc:
                status = "PARSER_PARTIAL"

                print(
                    "    Parser error:",
                    type(exc).__name__,
                    str(exc),
                )

        except Exception as exc:
            status = "RETRIEVAL_FAILED"

            print(
                "    Retrieval error:",
                type(exc).__name__,
                str(exc),
            )

        print("    Status:", status)

        counts[status] = counts.get(
            status,
            0,
        ) + 1

        print()

    print("========== SUMMARY ==========")

    for status, count in sorted(
        counts.items()
    ):
        print(
            f"{status}: {count}"
        )


if __name__ == "__main__":
    main()