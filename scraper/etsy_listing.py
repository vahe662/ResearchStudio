import os

from parsers.etsy_listing import EtsyListingParser


class EtsyListingScraper:

    def __init__(self, provider):

        self.provider = provider
        self.parser = EtsyListingParser()

    # =====================================================

    def scrape(self, listing_url):

        print(f"Downloading: {listing_url}")

        html = self.provider.get(listing_url)

        if not html:

            print("ERROR: Failed to download listing.")

            return None

        self.save_debug_html(html)

        result = self.parser.parse(html)

        return result

    # =====================================================

    def save_debug_html(self, html):

        os.makedirs("debug", exist_ok=True)

        filename = os.path.join(
            "debug",
            "listing_page.html"
        )

        with open(
            filename,
            "w",
            encoding="utf-8"
        ) as f:

            f.write(html)

        print(f"Saved {filename}")