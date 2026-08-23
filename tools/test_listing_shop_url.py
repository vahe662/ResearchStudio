from pathlib import Path

from parsers.etsy_listing import EtsyListingParser


def main():
    html_path = Path("tools/shop_page_debug.html")

    if not html_path.exists():
        raise FileNotFoundError(
            f"Could not find {html_path}"
        )

    html = html_path.read_text(
        encoding="utf-8"
    )

    parser = EtsyListingParser()
    result = parser.parse(html)

    print()
    print("========== LISTING PARSER TEST ==========")
    print("Title:", result.get("title"))
    print("Shop:", result.get("shop"))
    print("Shop URL:", result.get("shop_url"))
    print("Rating:", result.get("rating"))
    print("Reviews:", result.get("review_count"))
    print("==========================================")
if __name__ == "__main__":
        main()