import re

from bs4 import BeautifulSoup

from models.ingredient_product import IngredientProduct


class BrambleBerryParser:

    def parse(self, html: str, url: str) -> IngredientProduct:

        soup = BeautifulSoup(html, "lxml")

        product = IngredientProduct()

        product.supplier = "Bramble Berry"
        product.product_url = url

        # ----------------------------
        # Product Name
        # ----------------------------
        title = soup.find("h1")

        if title:
            product.name = title.get_text(strip=True)

        # ----------------------------
        # SKU
        # ----------------------------
        match = re.search(r"/([A-Z]+\d+)\.html", url)

        if match:
            product.supplier_sku = match.group(1)

        # ----------------------------
        # Main Image
        # ----------------------------
        image = soup.select_one("img")

        if image and image.get("src"):
            product.image_url = image["src"]

        return product
