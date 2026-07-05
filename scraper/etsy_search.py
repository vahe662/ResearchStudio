import json
import urllib.parse

import requests
from bs4 import BeautifulSoup

from config import SCRAPE_DO_TOKEN


def search(keyword, pages=1):
    """
    Search Etsy and return a list of products.
    """

    target = f"https://www.etsy.com/search?q={keyword.replace(' ', '+')}"

    encoded = urllib.parse.quote(target, safe="")

    url = (
        f"https://api.scrape.do/"
        f"?token={SCRAPE_DO_TOKEN}"
        f"&url={encoded}"
        f"&super=true"
    )

    response = requests.get(url, timeout=60)

    soup = BeautifulSoup(response.text, "html.parser")

    products = []

    for script in soup.find_all("script", type="application/ld+json"):

        try:

            data = json.loads(script.string)

            if data.get("@type") != "ItemList":
                continue

            for item in data["itemListElement"]:

                product = item["item"]

                products.append({

                    "title": product.get("name"),

                    "price": product.get("offers", {}).get("price"),

                    "shop": product.get("brand", {}).get("name"),

                    "url": product.get("url"),

                    "image": product.get("image")

                })

        except Exception:
            pass

    return products