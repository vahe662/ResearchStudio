import json

from bs4 import BeautifulSoup

from models.listing import Listing


class EtsySearchParser:

    def parse(self, html):

        listings = []

        soup = BeautifulSoup(html, "html.parser")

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

                    listing = Listing(
                        listing_id=listing_id,
                        title=product["name"],
                        price=float(product["offers"]["price"]),
                        shop=product["brand"]["name"],
                        rating=0.0,
                        review_count=0,
                        image_url=product["image"],
                        listing_url=url,
                    )

                    listings.append(listing)

            except Exception as e:

                print(f"Parser error: {e}")

        return listings