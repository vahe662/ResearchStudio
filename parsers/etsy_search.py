import json
import re
import logging
import traceback

from bs4 import BeautifulSoup

from etsy_models.listing import Listing

logger = logging.getLogger(__name__)

class EtsySearchParser:

    def parse(self, html):
        try:
            soup = BeautifulSoup(html, "html.parser")
            listings_dict = {}
            rendered_ids = set()

            # 1. DISCOVER RENDERED IDS AND DATA (Fallback parsing included)
            # Using combined selector for single traversal
            combined_selector = ".v2-listing-card[data-listing-id], [data-listing-id].search-listing-card--desktop, [data-behat-listing-card]"
            for card in soup.select(combined_selector):
                lid = card.get("data-listing-id") or card.get("data-behat-listing-id")
                if lid:
                    lid_str = str(lid)
                    rendered_ids.add(lid_str)
                    
                    # FALLBACK: Try to parse details from the card itself
                    # This ensures we have data even if hydration fails for this page
                    listing = self._parse_card(card, lid_str)
                    listings_dict[lid_str] = listing

            # Also check LD+JSON for rendered IDs
            for script in soup.find_all("script", type="application/ld+json"):
                if not script.string: continue
                try:
                    data = json.loads(script.string)
                    if data.get("@type") == "ItemList":
                        for item in data.get("itemListElement", []):
                            product = item.get("item")
                            if product:
                                url = product.get("url", "")
                                if "/listing/" in url:
                                    lid = url.split("/listing/")[1].split("/")[0]
                                    lid_str = str(lid)
                                    rendered_ids.add(lid_str)
                                    if lid_str not in listings_dict:
                                        listings_dict[lid_str] = Listing(
                                            listing_id=lid_str,
                                            listing_url=f"https://www.etsy.com/listing/{lid_str}"
                                        )
                except:
                    continue

            logger.info(f"Discovered {len(rendered_ids)} rendered IDs.")

            # 2. DISCOVER SHADOW IDS (SearchPathwaysSpec)
            pathway_ids = self._extract_pathway_ids(soup)
            
            # 3. MERGE & CLASSIFY
            all_discovered = set(rendered_ids) | set(pathway_ids)
            
            final_listings = []
            for lid in all_discovered:
                is_shadow = lid not in rendered_ids
                if lid in listings_dict:
                    listing = listings_dict[lid]
                    listing.is_shadow = is_shadow
                else:
                    listing = Listing(
                        listing_id=lid,
                        is_shadow=is_shadow,
                        listing_url=f"https://www.etsy.com/listing/{lid}"
                    )
                final_listings.append(listing)

            logger.info(f"Total discovery: {len(final_listings)} listings ({len(rendered_ids)} rendered, {len(final_listings) - len(rendered_ids)} shadow)")
            return final_listings
        except Exception as e:
            logger.error(f"Error in EtsySearchParser.parse: {e}")
            raise

    def _parse_card(self, card, lid):
        """Extracts basic listing data from a search result card HTML."""
        # Title
        title = ""
        title_tag = card.select_one("h3.v2-listing-card__title, .wt-text-caption")
        if title_tag:
            title = title_tag.text.strip()

        # Price
        price_val = 0.0
        price_tag = card.select_one(".currency-value, .wt-text-title-01")
        if price_tag:
            try:
                price_str = price_tag.text.replace(",", "").strip()
                price_val = float(price_str)
            except ValueError:
                pass

        # Shop
        shop = ""
        shop_tag = card.select_one(".clickable-shop-name, .wt-text-caption-02")
        if shop_tag:
            shop = shop_tag.text.strip()

        # Rating & Review Count
        rating = 0.0
        review_count = 0
        rating_tag = card.select_one(".shop-name-with-rating .wt-text-title-small, .wt-star-rating__rating-number")
        if rating_tag:
            try:
                rating = float(rating_tag.text.strip())
            except ValueError:
                pass
        
        review_tag = card.select_one(".shop-name-with-rating p.wt-text-body-smaller, .wt-star-rating__review-count")
        if review_tag:
            rev_text = review_tag.text.replace("(", "").replace(")", "").replace(",", "").strip()
            try:
                review_count = int(rev_text)
            except ValueError:
                pass

        return Listing(
            listing_id=lid,
            title=title,
            price=price_val,
            shop=shop,
            rating=rating,
            review_count=review_count,
            listing_url=f"https://www.etsy.com/listing/{lid}"
        )

    def _extract_pathway_ids(self, soup):
        # Try finding in neu-spec-placeholder scripts (usual location)
        scripts = soup.find_all("script", attrs={"data-neu-spec-placeholder-data": "1"})
        # Fallback to any script that might contain the spec
        if not scripts:
            scripts = [s for s in soup.find_all("script") if "SearchPathwaysSpec" in s.get_text()]
            
        all_pathway_ids = []
        for script in scripts:
            content = script.get_text().strip()
            if not content: continue
            try:
                # If it's a JSON block
                if content.startswith('{') and content.endswith('}'):
                    data = json.loads(content)
                else:
                    # Try to extract JSON from within JS
                    # Use greedy match to capture nested braces
                    match = re.search(r'({.*SearchPathwaysSpec.*})', content, re.DOTALL)
                    if match:
                        data = json.loads(match.group(1))
                    else:
                        continue

                spec_name = data.get("spec_name", "")
                if "SearchPathwaysSpec" in spec_name or "SearchPathwaysSpec" in str(data):
                    ids = data.get("args", {}).get("listing_ids", [])
                    if ids:
                        logger.info(f"Discovered {len(ids)} shadow IDs via SearchPathwaysSpec")
                        all_pathway_ids.extend([str(i) for i in ids])
            except Exception as e:
                logger.debug(f"Failed to parse script for pathway IDs: {e}")
                continue
        return list(set(all_pathway_ids))
