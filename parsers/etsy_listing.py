from parsers.ingredient_parser import IngredientParser
import json
import re
import logging
import traceback
import time
from ui.debug.debug_manager import DebugManager

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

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

    def parse(self, html, listing_id=None):
        try:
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
                "shop_url": "",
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

                    raw_data = None
                    start_json = time.perf_counter()
                    if listing_id:
                        DebugManager.instance().listings().parse_started(listing_id)
                    try:
                        raw_data = json.loads(script.string)
                    finally:
                        duration = time.perf_counter() - start_json
                        DebugManager.instance().performance().record_duration("JSON Parse", duration)
                        if listing_id:
                            DebugManager.instance().listings().parse_finished(listing_id)

                    if not raw_data:
                        continue

                    # Handle list of objects or single object
                    if isinstance(raw_data, list):
                        items = raw_data
                    elif isinstance(raw_data, dict) and "@graph" in raw_data:
                        items = raw_data["@graph"]
                    else:
                        items = [raw_data]

                    product_data = None
                    for data in items:
                        if not isinstance(data, dict):
                            continue
                            
                        types = data.get("@type")
                        
                        # Handle multiple types or single type
                        if isinstance(types, list):
                            if "Product" not in types:
                                continue
                        else:
                            if types != "Product":
                                continue

                        logger.debug("Found Product in LD+JSON")
                        product_data = data
                        break
                    
                    if not product_data:
                        continue
                        
                    data = product_data
                    offers = data.get("offers")

                    if not offers:
                        logger.debug("No offers found in LD+JSON")
                        continue

                    # ---------------------------------
                    # TITLE
                    # ---------------------------------
                    result["title"] = self.clean_text(data.get("name", ""))

                    # ---------------------------------
                    # PRICE
                    # ---------------------------------
                    logger.debug("Extracting price")
                    prices = []

                    if isinstance(offers, dict):
                        result["currency"] = offers.get("priceCurrency", "")
                        for key in ("price", "lowPrice", "highPrice"):
                            value = offers.get(key)
                            if value not in (None, ""):
                                try:
                                    prices.append(float(value))
                                except Exception:
                                    pass

                    elif isinstance(offers, list):
                        for offer in offers:
                            try:
                                currency = offer.get("priceCurrency")
                                if currency and not result["currency"]:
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
                    logger.debug("Extracting shop")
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
                    logger.debug("Extracting rating")
                    aggregate = data.get("aggregateRating", {})
                    if aggregate:
                        try:
                            result["rating"] = float(aggregate.get("ratingValue", 0))
                        except Exception:
                            result["rating"] = 0.0
                        try:
                            result["review_count"] = int(aggregate.get("reviewCount", 0))
                        except Exception:
                            result["review_count"] = 0

                    # ---------------------------------
                    # DESCRIPTION
                    # ---------------------------------
                    result["description"] = data.get("description", "")
                    
                    # ---------------------------------
                    # IMAGE
                    # ---------------------------------
                    logger.debug("Extracting image")
                    images = data.get("image", [])
                    image_urls = []
                    if isinstance(images, list):
                        for img in images:
                            if isinstance(img, dict):
                                u = img.get("contentUrl") or img.get("contentURL") or ""
                                if u: image_urls.append(u)
                            elif isinstance(img, str):
                                image_urls.append(img)
                    elif isinstance(images, str):
                        image_urls.append(images)
                    if image_urls:
                        result["image_url"] = image_urls[0]
                        result["image_urls"] = image_urls

                    # ---------------------------------
                    # MATERIALS
                    # ---------------------------------
                    logger.debug("Extracting materials")
                    result["materials"] = self.extract_materials(data)

                    # ---------------------------------
                    # INGREDIENTS
                    # ---------------------------------
                    logger.debug("Extracting ingredients")
                    material = data.get("material", "")
                    start_ingr = time.perf_counter()
                    if listing_id:
                        DebugManager.instance().listings().ingredient_parse_started(listing_id)
                    try:
                        result["ingredients"] = (
                            IngredientParser().extract(
                                result["description"],
                                material
                            )
                        )
                    except Exception as e:
                        logger.error(f"Error in IngredientParser().extract: {e}")
                        # Don't raise, just continue with empty ingredients
                    finally:
                        duration = time.perf_counter() - start_ingr
                        DebugManager.instance().performance().record_duration("Ingredient Parse", duration)
                        if listing_id:
                            DebugManager.instance().listings().ingredient_parse_finished(listing_id)
                    
                    # ---------------------------------
                    # BADGES
                    # ---------------------------------
                    logger.debug("Extracting badges")
                    badge_text = soup.get_text(" ", strip=True).lower()
                    if "bestseller" in badge_text:
                        result["bestseller"] = True

                    etsy_pick_selectors = [
                        '[data-testid*="etsy"]',
                        '[data-testid*="pick"]',
                        '[aria-label*="Etsy"]',
                        '[aria-label*="Pick"]',
                    ]

                    for selector in etsy_pick_selectors:
                        element = soup.select_one(selector)
                        if element:
                            text = element.get_text(" ", strip=True).lower()
                            if "etsy" in text and "pick" in text:
                                result["etsy_pick"] = True
                                break

                    if not result["etsy_pick"]:
                        page_text = soup.get_text(" ", strip=True).lower()
                        if "etsy’s pick" in page_text or "etsy's pick" in page_text:
                            result["etsy_pick"] = True

                    logger.debug("Finished parsing LD+JSON Product")
                    break

                except Exception as e:
                    logger.error(f"JSON ERROR in LD+JSON script: {e}")

            # ---------------------------------
            # DISCOVER REAL SHOP URL
            # ---------------------------------
            if not result.get("shop_url"):
                shop_tag = soup.select_one(
                    "a[href*='/shop/'] .wt-text-body-01, "
                    "a[href*='/shop/']"
                )

                if shop_tag:
                    shop_href = (
                        shop_tag.get("href", "")
                        .strip()
                    )
                    shop_href = shop_href.split("?", 1)[0]
                    if shop_href:
                        if shop_href.startswith("/"):
                            result["shop_url"] = (
                                "https://www.etsy.com"
                                + shop_href
                            )
                        elif shop_href.startswith(
                            "https://"
                        ):
                            result["shop_url"] = shop_href

                    if not result.get("shop"):
                        result["shop"] = self.clean_text(
                            shop_tag.text
                        )

            # FALLBACK PARSING if LD+JSON failed
            if not result.get("title"):


                logger.info("LD+JSON parsing failed or incomplete, attempting DOM fallback")
                
                # Title Fallback
                title_tag = soup.select_one("h1[data-buy-box-listing-title='true'], h1.wt-text-body-01, h1")
                if title_tag:
                    result["title"] = self.clean_text(title_tag.text)
                
                # Shop Fallback
                shop_tag = soup.select_one("a[href*='/shop/'] .wt-text-body-01, a[href*='/shop/']")
                if shop_tag:
                    result["shop"] = self.clean_text(shop_tag.text)
                
                # Price Fallback
                price_tag = soup.select_one(".wt-text-title-03, .wt-text-title-01, span.currency-value")
                if price_tag:
                    try:
                        p_str = price_tag.text.replace(",", "").strip()
                        p_val = float(re.search(r"(\d+\.?\d*)", p_str).group(1))
                        result["price"] = p_val
                        result["price_min"] = p_val
                        result["price_max"] = p_val
                    except:
                        pass

            if not result.get("title"):
                logger.warning("EtsyListingParser.parse: No title found, returning None")
                return None

            return result
        except Exception as e:
            logger.error(f"Error in EtsyListingParser.parse: {e}")
            raise
