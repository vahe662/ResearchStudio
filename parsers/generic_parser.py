import logging
import re

from bs4 import BeautifulSoup

from models.supplier import Supplier

logger = logging.getLogger(__name__)

class GenericParser:
    def __init__(self, supplier: Supplier):
        self.supplier = supplier

    def parse_search_results(self, html):
        soup = BeautifulSoup(html, "html.parser")
        products = []
        
        # If no title selector, we can't find products
        if not self.supplier.title_selector:
            return []
            
        title_elements = soup.select(self.supplier.title_selector)
        
        for el in title_elements:
            product = {
                "title": el.get_text(strip=True),
                "url": None,
                "shop": self.supplier.name,
                "currency": self.supplier.currency or "USD"
            }
            
            # Try to find URL in or around title
            link = el.find_parent("a") or el.find("a")
            if link and link.get("href"):
                product["url"] = self._normalize_url(link.get("href"))
                
            products.append(product)
            
        return products

    def parse_product_details(self, html):
        soup = BeautifulSoup(html, "html.parser")
        
        result = {
            "title": self._select_text(soup, self.supplier.title_selector),
            "price": self._select_price(soup, self.supplier.price_selector),
            "description": self._select_text(soup, self.supplier.description_selector),
            "image_url": self._select_attr(soup, self.supplier.image_selector, "src"),
            "sku": self._select_text(soup, self.supplier.sku_selector),
            "ingredients_text": self._select_text(soup, self.supplier.ingredient_selector),
            "materials_text": self._select_text(soup, self.supplier.material_selector),
            "currency": self.supplier.currency or "USD",
            "shop": self.supplier.name
        }
        
        return result

    def _select_text(self, soup, selector):
        if not selector: return ""
        el = soup.select_one(selector)
        return el.get_text(strip=True) if el else ""

    def _select_attr(self, soup, selector, attr):
        if not selector: return ""
        el = soup.select_one(selector)
        if not el: return ""
        val = el.get(attr) or el.get(f"data-{attr}") or ""
        return val if isinstance(val, str) else ""

    def _select_price(self, soup, selector):
        text = self._select_text(soup, selector)
        if not text: return 0.0
        # Basic price extraction: find first number with optional decimal
        match = re.search(r"(\d+[\.,]\d+)", text)
        if match:
            try:
                return float(match.group(1).replace(",", "."))
            except:
                pass
        return 0.0

    def _normalize_url(self, url):
        if not url: return ""
        if url.startswith("http"): return url
        
        # If relative URL, prepend supplier website
        base = self.supplier.website or ""
        if base.endswith("/") and url.startswith("/"):
            return base + url[1:]
        elif not base.endswith("/") and not url.startswith("/"):
            return base + "/" + url
        return base + url
