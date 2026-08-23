from parsers.shop_page_parser import EtsyShopPageParser


def main():
    path = "tools/shop_page_debug.html"

    with open(path, "r", encoding="utf-8") as f:
        html = f.read()

    parser = EtsyShopPageParser()
    result = parser.parse(html)

    print()
    print("========== SHOP PARSER RESULT ==========")

    if result is None:
        print("NO RESULT")
        return

    for key, value in result.items():
        print(f"{key}: {value}")

    print()
    print("========== DONE ==========")


if __name__ == "__main__":
    main()