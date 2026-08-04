import requests
from bs4 import BeautifulSoup


class EtsyListingScraper:

    def __init__(self, provider):
        self.provider = provider

    def scrape(self, listing_url):

        print(f"Downloading: {listing_url}")

        html = self.provider.get(listing_url)

        soup = BeautifulSoup(html, "html.parser")

        result = {
            "listing_url": listing_url,
            "title": "",
            "price": 0.0,
            "rating": 0.0,
            "review_count": 0,
            "shop": "",
            "bestseller": False,
            "etsy_pick": False,
            "description": "",
            "ingredients": [],
            "html": html,
        }

        return result
