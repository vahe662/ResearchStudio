import json
import logging
from bs4 import BeautifulSoup
from etsy_models.listing import Listing

logger = logging.getLogger(__name__)

class EtsyHydrationParser:
    def parse(self, json_data):
        """
        Parses the JSON response from the verified listingCards hydration API.
        Returns a list of Listing objects.
        """
        if not json_data or "output" not in json_data:
            logger.error("Invalid hydration JSON data")
            return []

        listings = []
        output = json_data["output"]

        # Handle verified listingCards format
        if "listingCards" in output:
            lc_data = output["listingCards"]
            
            lc_type = type(lc_data).__name__
            if lc_type == "str":
                lc_type = "string"
            print(f"Type of listingCards: {lc_type}")
            
            fragments = []
            if isinstance(lc_data, dict):
                fragments.append(lc_data.get("html", ""))
            elif isinstance(lc_data, list):
                print(f"Number of fragments: {len(lc_data)}")
                for item in lc_data:
                    if isinstance(item, dict):
                        fragments.append(item.get("html", ""))
                    elif isinstance(item, str):
                        fragments.append(item)
            elif isinstance(lc_data, str):
                fragments.append(lc_data)
            
            total_cards = 0
            for i, html in enumerate(fragments):
                if html:
                    f_listings = self.parse_html_fragment(html)
                    print(f"Fragment {i} cards: {len(f_listings)}")
                    listings.extend(f_listings)
                    total_cards += len(f_listings)
                else:
                    print(f"Fragment {i} cards: 0 (Empty HTML)")
            
            print(f"Total cards parsed: {total_cards}")
            print(f"Total hydrated listings returned: {len(listings)}")
        
        return listings

    def parse_html_fragment(self, html):
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select(".v2-listing-card")
        listings = []

        for card in cards:
            lid = card.get("data-listing-id")
            if not lid:
                continue

            # Title
            title = ""
            title_tag = card.select_one("h3.v2-listing-card__title")
            if title_tag:
                title = title_tag.text.strip()

            # Price
            price_val = 0.0
            price_tag = card.select_one(".currency-value")
            if price_tag:
                try:
                    price_str = price_tag.text.replace(",", "").strip()
                    price_val = float(price_str)
                except ValueError:
                    pass

            # Shop
            shop = ""
            shop_tag = card.select_one(".clickable-shop-name")
            if shop_tag:
                shop = shop_tag.text.strip()

            # Rating & Review Count
            rating = 0.0
            review_count = 0
            
            # Use Improved Selectors (verified in verify_minimal_hydration.py)
            rating_tag = card.select_one(".shop-name-with-rating .wt-text-title-small")
            if rating_tag:
                try:
                    rating = float(rating_tag.text.strip())
                except ValueError:
                    pass
            
            review_tag = card.select_one(".shop-name-with-rating p.wt-text-body-smaller")
            if review_tag:
                review_count = self._parse_review_count(review_tag.text)

            # Bestseller / Etsy Pick
            is_bestseller = bool(card.select_one(".wt-badge--bestseller-color"))
            is_etsy_pick = bool(card.select_one(".wt-badge--picks-color"))

            # Image URL
            image_url = ""
            img_tag = card.select_one("img")
            if img_tag:
                image_url = img_tag.get("src") or img_tag.get("data-src") or ""

            listings.append(
                Listing(
                    listing_id=str(lid),
                    title=title,
                    price=price_val,
                    shop=shop,
                    rating=rating,
                    review_count=review_count,
                    bestseller=is_bestseller,
                    etsy_pick=is_etsy_pick,
                    image_url=image_url,
                    listing_url=f"https://www.etsy.com/listing/{lid}"
                )
            )
        
        return listings

    def _parse_review_count(self, text):
        if not text:
            return 0
        # Remove parentheses, commas, plus signs
        text = text.replace("(", "").replace(")", "").replace(",", "").replace("+", "").strip().lower()
        if 'k' in text:
            try:
                # Handle cases like 3.1k
                return int(float(text.replace('k', '')) * 1000)
            except ValueError:
                return 0
        try:
            return int(text)
        except ValueError:
            return 0
