from dataclasses import dataclass


@dataclass
class Listing:
    listing_id: str
    title: str
    price: float
    shop: str
    rating: float
    review_count: int
    image_url: str
    listing_url: str