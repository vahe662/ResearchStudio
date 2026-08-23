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

    result = service.update_shop_by_name(
        "TipsyGoatSoapCompany"
    )

    print()
    print("========== SHOP UPDATE RESULT ==========")

    shop = result["shop"]

    if shop:
        print("Shop ID:", shop["shop_id"])
        print("Shop:", shop["shop_name"])
        print("Reviews:", shop["review_count"])
        print("Rating:", shop["rating"])
        print("Sales:", shop["sales_count"])
        print("Admirers:", shop["admirers_count"])
        print(
            "Listings:",
            shop["listings_total_count"],
        )
        print("Status:", shop["status"])

    print()
    print("========== SIGNALS ==========")

    print("Direction:")
    print(result["signals"]["direction"])

    print()
    print("30 days:")
    print(
        result["signals"]["periods"].get(
            30,
            {},
        )
    )

    print()
    print("========== DONE ==========")


if __name__ == "__main__":
    main()