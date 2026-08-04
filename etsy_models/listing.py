from dataclasses import dataclass, field


@dataclass
class Listing:
    listing_id: str = ""

    title: str = ""
    description: str = ""

    shop: str = ""
    normalized_shop: str = ""

    price: float = 0.0
    price_min: float = 0.0
    price_max: float = 0.0
    currency: str = ""

    rating: float = 0.0
    review_count: int = 0

    bestseller: bool = False
    etsy_pick: bool = False

    category: str = ""

    materials: list[str] = field(default_factory=list)
    ingredients: list[str] = field(default_factory=list)

    image_url: str = ""                  # Primary image
    image_urls: list[str] = field(default_factory=list)
    is_shadow: bool = False

    listing_url: str = ""

    ships_from_country: str = ""
    ships_from_region: str = ""
