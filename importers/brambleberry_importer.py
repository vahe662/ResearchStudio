import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin


from database.database import create_database
from database.ingredient_repository import IngredientRepository


class BrambleBerryImporter:

    BASE = "https://www.brambleberry.com"

    def __init__(self):

        create_database()

        self.repo = IngredientRepository()

        self.headers = {
            "User-Agent":
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        }

    # =====================================================



    def get_product_links(self, category_url):

        print()
        print("Reading category:")
        print(category_url)

        response = requests.get(
            category_url,
            headers=self.headers,
            timeout=30
        )

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "lxml")
        print(soup.prettify()[:5000])

        links = set()

        for tile in soup.select("div.product-tile"):

            a = tile.select_one("div.product-tile-image a[href]")

            if not a:
                continue

            href = a["href"]

            links.add(urljoin(self.BASE, href))

        links = sorted(links)

        print(f"Found {len(links)} product links")

        return links

    # =====================================================

    def import_product(self, url,category_id):

        response = requests.get(
            url,
            headers=self.headers,
            timeout=30
        )

        if response.status_code != 200:
            return

        # --------------------------------------------
        # Save HTML for debugging
        # --------------------------------------------

        import os

        os.makedirs("debug", exist_ok=True)

        with open(
                "debug/brambleberry.html",
                "w",
                encoding="utf-8"
        ) as f:
            f.write(response.text)

        print("Saved HTML to:", os.path.abspath("debug/brambleberry.html"))

        # --------------------------------------------

        soup = BeautifulSoup(response.text, "lxml")

        h1 = soup.find("h1")

        if not h1:
            return

        title = h1.get_text(" ", strip=True)

        description = ""

        desc_div = soup.find("div", id="collapsible-details-1")

        if desc_div:
            description = desc_div.get_text(
                "\n",
                strip=True
            )

        spec_div = soup.find("div", id="collapsible-attributes-1")

        if spec_div:

            specs = spec_div.get_text(
                "\n",
                strip=True
            )

            # Keep the full text description
            if description:
                description += "\n\n"

            description += specs

            # ---------------------------------
            # Convert specifications to a dictionary
            # ---------------------------------

            lines = [
                line.strip()
                for line in specs.split("\n")
                if line.strip()
            ]

            details = {}

            i = 0

            while i < len(lines) - 1:

                key = lines[i]

                if key.endswith(":"):

                    details[key[:-1]] = lines[i + 1]
                    i += 2

                else:
                    i += 1

        print("\n" + "=" * 60)
        print(title)
        print("-" * 60)
        print(description)
        print("=" * 60)
        print()
        print("Parsed Details")
        print("-" * 40)

        for key, value in details.items():
            print(f"{key}: {value}")
            self.repo.add_ingredient(
                name=title,
                category_id=category_id,

                common_name=details.get("Ingredients (Common Name)"),
                inci_name=details.get("Ingredients (INCI Name)"),

                sap_bar=float(details["SAP (bar) Value"])
                if details.get("SAP (bar) Value") else None,

                koh_value=float(details["KOH (liquid) Value"])
                if details.get("KOH (liquid) Value") else None,

                origin=details.get("Origin"),
                extraction_method=details.get("Extraction Method"),
                part_of_plant=details.get("Part of Plant"),

                melting_point=details.get("Melting Point"),
                oil_color=details.get("Oil Color"),
                scent=details.get("Scent of Oil"),

                shelf_life=details.get("Shelf Life"),
                shelf_life_details=details.get("Shelf Life Details"),
                usage_instructions=details.get("Usage Instructions"),

                description=description
            )



        print("Imported:", title)

    # =====================================================

    def import_category(self, category_url):

        links = self.get_product_links(category_url)
        print("Found", len(links), "product links")
        oil = self.repo.get_category("Oil")

        if oil is None:
            self.repo.add_category(
                "Oil",
                "Carrier oils, fixed oils, and base oils."
            )
            oil = self.repo.get_category("Oil")

        category_id = oil[0]

        print()

        print("=" * 60)
        print("IMPORTING")
        print("=" * 60)

        for link in links:
            self.import_product(link, category_id)

        print()

        print("Finished.")




if __name__ == "__main__":

    importer = BrambleBerryImporter()

    importer.import_category(
        "https://www.brambleberry.com/shop-by-product/oils"
    )
