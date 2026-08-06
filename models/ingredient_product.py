from dataclasses import dataclass


@dataclass
class IngredientProduct:
    # Supplier
    supplier: str = ""
    supplier_sku: str = ""

    # Ingredient
    name: str = ""
    inci: str | None = None
    category: str | None = None

    # Product Information
    description: str | None = None
    usage: str | None = None
    benefits: str | None = None

    # Specifications
    shelf_life: str | None = None
    country_of_origin: str | None = None
    usage_rate: str | None = None

    # URLs
    product_url: str = ""
    image_url: str | None = None

    # Price
    price: float | None = None
    currency: str | None = None
    package_size: str | None = None
