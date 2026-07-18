print(">>> USING PARSERS/ETSY_SEARCH.PY <<<")
import json
import re

from bs4 import BeautifulSoup

from etsy_models.listing import Listing


class EtsySearchParser:

    def parse(self, html):
        print("######## PARSE() CALLED ########")

        soup = BeautifulSoup(html, "html.parser")

        listings = []
        seen = set()
        print("Parser started")

        cards = soup.select("[data-listing-id]")

        print(f"Found {len(cards)} listing cards.")

        for card in cards:

            try:

                listing_id = card.get("data-listing-id")

                if not listing_id or listing_id in seen:
                    continue

                seen.add(listing_id)

                title = ""
                listing_url = ""

                link = card.select_one("a[aria-label]")

                if link:
                    title = link.get("aria-label", "").strip()
                    listing_url = link.get("href", "")

                if listing_url.startswith("/"):
                    listing_url = "https://www.etsy.com" + listing_url

                image = ""

                img = card.select_one("img")

                if img:
                    image = img.get("src") or img.get("data-src") or ""

                text = card.get_text(" ", strip=True)

                price = 0.0

                m = re.search(r"\$([0-9]+(?:\.[0-9]{2})?)", text)

                if m:
                    price = float(m.group(1))

                shop = ""

                shop_span = card.select_one("[data-shop-name]")

                if shop_span:
                    shop = shop_span.get_text(strip=True)

                rating = 0.0

                m = re.search(r"([1-5]\.[0-9])\s*\(", text)

                if m:
                    rating = float(m.group(1))

                reviews = 0

                m = re.search(r"\(([0-9,]+)\)", text)

                if m:
                    reviews = int(m.group(1).replace(",", ""))

                listings.append(
                    Listing(
                        listing_id=listing_id,
                        title=title,
                        price=price,
                        shop=shop,
                        rating=rating,
                        review_count=reviews,
                        image_url=image,
                        listing_url=listing_url,
                    )
                )

            except Exception as e:
                print("Card parser:", e)

        if listings:
            print(f"HTML parser returned {len(listings)} products.")
            return listings

        print("HTML parser failed. Using JSON parser...")

        for script in soup.find_all("script", type="application/ld+json"):

            if not script.string:
                continue

            try:

                data = json.loads(script.string)

                if data.get("@type") != "ItemList":
                    continue

                for item in data["itemListElement"]:

                    product = item["item"]

                    url = product["url"]

                    listing_id = url.split("/listing/")[1].split("/")[0]

                    listings.append(
                        Listing(
                            listing_id=listing_id,
                            title=product["name"],
                            price=float(product["offers"]["price"]),
                            shop=product["brand"]["name"],
                            rating=0.0,
                            review_count=0,
                            image_url=product["image"],
                            listing_url=url,
                        )
                    )

            except Exception as e:
                print("JSON parser:", e)

        print(f"JSON parser returned {len(listings)} products.")

        return listings