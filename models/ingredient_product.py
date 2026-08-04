from dataclasses import dataclass
from typing import Optional


@dataclass
class IngredientProduct:
    # Supplier
    supplier: str = ""
    supplier_sku: str = ""

    # Ingredient
    name: str = ""
    inci: Optional[str] = None
    category: Optional[str] = None

    # Product Information
    description: Optional[str] = None
    usage: Optional[str] = None
    benefits: Optional[str] = None

    # Specifications
    shelf_life: Optional[str] = None
    country_of_origin: Optional[str] = None
    usage_rate: Optional[str] = None

    # URLs
    product_url: str = ""
    image_url: Optional[str] = None

    # Price
    price: Optional[float] = None
    currency: Optional[str] = None
    package_size: Optional[str] = None
