import sqlite3

from database.database import DATABASE
from database.shop_repository import ShopRepository
from services.shop_intelligence_service import (
    ShopIntelligenceService,
)


def main():
    repository = ShopRepository(DATABASE)

    service = ShopIntelligenceService(
        repository=repository
    )

    # ---------------------------------------------------------
    # Select up to 10 shops that already have real shop URLs.
    # ---------------------------------------------------------
    connection = sqlite3.connect(
        repository.database_path
    )
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute(
            """
            SELECT
                shop_id,
                shop_name,
                shop_url,
                review_count
            FROM shops
            WHERE shop_url IS NOT NULL
              AND TRIM(shop_url) <> ''
            ORDER BY review_count DESC
            LIMIT 10
            """
        ).fetchall()
    finally:
        connection.close()

    print()
    print("========== SHOP BATCH TEST ==========")
    print("Shops selected:", len(rows))
    print()

    results = []

    for index, row in enumerate(
        rows,
        start=1,
    ):
        print(
            f"[{index}/{len(rows)}] "
            f"{row['shop_name']}"
        )

        print(
            f"    Reviews before: "
            f"{row['review_count']}"
        )

        try:
            result = service.update_shop(
                row["shop_url"]
            )

            signals = result["signals"]
            shop = result["shop"]

            current_reviews = (
                shop["review_count"]
                if shop is not None
                else None
            )

            print(
                f"    Current reviews: "
                f"{current_reviews}"
            )

            print(
                f"    Direction: "
                f"{signals.get('direction')}"
            )

            p30 = (
                signals
                .get("periods", {})
                .get(30, {})
            )

            if p30.get("available"):
                print(
                    f"    30d review change: "
                    f"{p30.get('review_change', 0):+,}"
                )
            else:
                print(
                    "    30d review change: "
                    "insufficient history"
                )

            results.append(result)

        except Exception as exc:
            print(
                f"    ERROR: {type(exc).__name__}: {exc}"
            )

        print()

    print("========== BATCH COMPLETE ==========")
    print("Processed:", len(results))


if __name__ == "__main__":
    main()