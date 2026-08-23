import sqlite3

from database.database import DATABASE
from parsers.etsy_listing import EtsyListingParser
from providers.scrapedo import ScrapeDoProvider
from services.shop_intelligence_service import (
    ShopIntelligenceService,
)
from database.shop_repository import ShopRepository


def main():
    provider = ScrapeDoProvider()
    listing_parser = EtsyListingParser()

    repository = ShopRepository(DATABASE)

    shop_service = ShopIntelligenceService(
        repository=repository,
        provider=provider,
    )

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
    print("========== SHOP DISCOVERY + SNAPSHOT ==========")
    print("Listings selected:", len(rows))
    print()

    discovered = 0
    snapshots = 0
    errors = 0

    for index, row in enumerate(
        rows,
        start=1,
    ):
        print(
            f"[{index}/{len(rows)}] "
            f"{row['title']}"
        )
        print(
            f"    Existing shop: {row['shop']}"
        )
        print(
            f"    Listing: {row['listing_url']}"
        )

        try:
            # -------------------------------------------------
            # 1. Fetch listing page
            # -------------------------------------------------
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
                session_id="shop_discovery",
            )

            if not html:
                print(
                    "    ERROR: listing returned no HTML"
                )
                errors += 1
                print()
                continue

            # -------------------------------------------------
            # 2. Discover canonical shop URL
            # -------------------------------------------------
            listing_result = listing_parser.parse(
                html
            )

            shop_name = listing_result.get(
                "shop",
                "",
            )

            shop_url = listing_result.get(
                "shop_url",
                "",
            )

            print(
                f"    Parsed shop: {shop_name}"
            )
            print(
                f"    Verified shop URL: {shop_url}"
            )

            if not shop_url:
                print(
                    "    ERROR: no shop URL discovered"
                )
                errors += 1
                print()
                continue

            discovered += 1

            # -------------------------------------------------
            # 3. Fetch shop page and save snapshot
            # -------------------------------------------------
            result = shop_service.update_shop(
                shop_url
            )

            shop = result.get("shop")
            signals = result.get(
                "signals",
                {},
            )

            if shop:
                snapshots += 1

                print(
                    f"    Shop ID: "
                    f"{shop['shop_id']}"
                )
                print(
                    f"    Reviews: "
                    f"{shop['review_count']}"
                )
                print(
                    f"    Rating: "
                    f"{shop['rating']}"
                )
                print(
                    f"    Sales: "
                    f"{shop['sales_count']}"
                )
                print(
                    f"    Listings: "
                    f"{shop['listings_total_count']}"
                )
                print(
                    f"    Direction: "
                    f"{signals.get('direction')}"
                )
            else:
                print(
                    "    ERROR: snapshot returned no shop"
                )
                errors += 1

        except Exception as exc:
            errors += 1

            print(
                f"    ERROR: "
                f"{type(exc).__name__}: {exc}"
            )

        print()

    print("========== COMPLETE ==========")
    print(
        "Verified shop URLs:",
        discovered,
    )
    print(
        "Snapshots saved:",
        snapshots,
    )
    print(
        "Errors:",
        errors,
    )


if __name__ == "__main__":
    main()