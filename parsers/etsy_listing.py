from parsers.ingredient_parser import IngredientParser
import json
import re

from bs4 import BeautifulSoup


class EtsyListingParser:

    def clean_text(self, text):

        if not text:
            return ""

        text = text.replace("\r", "")
        text = text.replace("\t", " ")
        text = text.replace("&amp;", "&")
        text = re.sub(r"\s+", " ", text)

        return text.strip()

    # ---------------------------------------------------------

    def unique(self, items):

        result = []
        
        seen = set()

        for item in items:

            item = self.clean_text(item)

            if not item:
                continue

            key = item.lower()

            if key in seen:
                continue

            seen.add(key)
            result.append(item)

        return result

    # ---------------------------------------------------------

    def extract_materials(self, data):

        material = data.get("material", "")

        if not material:
            return []

        if isinstance(material, list):
            return self.unique(material)

        return self.unique(
            [
                x.strip()
                for x in material.split("/")
                if x.strip()
            ]
        )

    # ---------------------------------------------------------

    def parse(self, html):

        print("######## LISTING PARSER ########")

        soup = BeautifulSoup(html, "html.parser")

        result = {

            "title": "",

            "price": 0.0,
            "price_min": 0.0,
            "price_max": 0.0,
            "currency": "",

            "rating": 0.0,
            "review_count": 0,

            "shop": "",

            "bestseller": False,
            "etsy_pick": False,

            "description": "",

            "image_url": "",

            "ingredients": [],
            "materials": []

        }

        scripts = soup.select('script[type="application/ld+json"]')

        for script in scripts:

            try:

                if not script.string:
                    continue

                data = json.loads(script.string)

                types = data.get("@type")

                if isinstance(types, list):

                    if "Product" not in types:
                        continue

                else:

                    if types != "Product":
                        continue

                offers = data.get("offers")

                if not offers:
                    continue

                # ---------------------------------
                # TITLE
                # ---------------------------------

                result["title"] = data.get("name", "")

                # ---------------------------------
                # PRICE
                # ---------------------------------

                prices = []

                if isinstance(offers, dict):

                    result["currency"] = offers.get(
                        "priceCurrency",
                        ""
                    )

                    for key in (
                        "price",
                        "lowPrice",
                        "highPrice"
                    ):

                        value = offers.get(key)

                        if value not in (None, ""):

                            try:
                                prices.append(float(value))
                            except Exception:
                                pass

                elif isinstance(offers, list):

                    for offer in offers:

                        try:

                            currency = offer.get(
                                "priceCurrency"
                            )

                            if (
                                currency
                                and not result["currency"]
                            ):
                                result["currency"] = currency

                            value = offer.get("price")

                            if value is not None:
                                prices.append(float(value))

                        except Exception:
                            pass

                prices = sorted(set(prices))

                if prices:

                    result["price_min"] = prices[0]
                    result["price_max"] = prices[-1]
                    result["price"] = prices[0]

                # ---------------------------------
                # SHOP
                # ---------------------------------

                brand = data.get("brand", {})

                if isinstance(brand, dict):
                    result["shop"] = brand.get("name", "")

                if not result["shop"]:

                    seller = data.get("seller", {})

                    if isinstance(seller, dict):
                        result["shop"] = seller.get("name", "")

                # ---------------------------------
                # RATING
                # ---------------------------------

                aggregate = data.get(
                    "aggregateRating",
                    {}
                )

                if aggregate:

                    try:
                        result["rating"] = float(
                            aggregate.get(
                                "ratingValue",
                                0
                            )
                        )
                    except Exception:
                        result["rating"] = 0.0

                    try:
                        result["review_count"] = int(
                            aggregate.get(
                                "reviewCount",
                                0
                            )
                        )
                    except Exception:
                        result["review_count"] = 0

                # ---------------------------------
                # DESCRIPTION
                # ---------------------------------

                result["description"] = data.get(
                    "description",
                    ""
                )
                # ---------------------------------
                # IMAGE
                # ---------------------------------

                images = data.get("image", [])

                if isinstance(images, list) and images:

                    first = images[0]

                    if isinstance(first, dict):
                        result["image_url"] = first.get(
                            "contentUrl",
                            first.get("contentURL", "")
                        )

                    elif isinstance(first, str):
                        result["image_url"] = first

                # ---------------------------------
                # MATERIALS
                # ---------------------------------

                result["materials"] = self.extract_materials(
                    data
                )

                # ---------------------------------
                # INGREDIENTS
                # ---------------------------------

                material = data.get(
                    "material",
                    ""
                )

                result["ingredients"] = (
                    IngredientParser().extract(
                        result["description"],
                        material
                    )
                )

                # ---------------------------------
                # BADGES
                # ---------------------------------

                badge_text = soup.get_text(
                    " ",
                    strip=True
                ).lower()

                if "bestseller" in badge_text:
                    result["bestseller"] = True

                etsy_pick_selectors = [

                    '[data-testid*="etsy"]',
                    '[data-testid*="pick"]',

                    '[aria-label*="Etsy"]',
                    '[aria-label*="Pick"]',

                ]

                for selector in etsy_pick_selectors:

                    element = soup.select_one(
                        selector
                    )

                    if element:

                        text = element.get_text(
                            " ",
                            strip=True
                        ).lower()

                        if (
                            "etsy" in text
                            and "pick" in text
                        ):
                            result["etsy_pick"] = True
                            break

                if not result["etsy_pick"]:

                    page_text = soup.get_text(
                        " ",
                        strip=True
                    ).lower()

                    if (
                        "etsy’s pick" in page_text
                        or "etsy's pick" in page_text
                    ):
                        result["etsy_pick"] = True

                break

            except Exception as e:

                print("JSON ERROR:", e)

        # ---------------------------------------------------------
        # DEBUG OUTPUT
        # ---------------------------------------------------------

        print("=" * 60)
        print("TITLE       :", result["title"])
        print("SHOP        :", result["shop"])
        print("PRICE       :", result["price"])
        print("CURRENCY    :", result["currency"])
        print("RATING      :", result["rating"])
        print("REVIEWS     :", result["review_count"])
        print("BESTSELLER  :", result["bestseller"])
        print("ETSY PICK   :", result["etsy_pick"])
        print("INGREDIENTS :", len(result["ingredients"]))
        print("MATERIALS   :", len(result["materials"]))
        print("=" * 60)

        return result