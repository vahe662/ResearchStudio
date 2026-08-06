from dataclasses import dataclass
from datetime import datetime


@dataclass
class Supplier:
    id: int | None = None
    name: str = ""
    website: str | None = None
    country: str | None = None
    currency: str | None = "USD"
    category: str | None = None
    enabled: bool = True
    search_url_template: str | None = None
    product_url_pattern: str | None = None
    notes: str | None = None
    
    # Extraction Rules
    title_selector: str | None = None
    price_selector: str | None = None
    description_selector: str | None = None
    image_selector: str | None = None
    sku_selector: str | None = None
    ingredient_selector: str | None = None
    material_selector: str | None = None
    pagination_selector: str | None = None
    next_page_selector: str | None = None
    
    # Health
    status: str | None = "Unknown"
    last_test: datetime | None = None
    response_time: float | None = None
    products_found: int | None = 0
    error_log: str | None = None
    
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_row(cls, row):
        if not row:
            return None
        
        # Helper to convert sqlite row to dict
        d = dict(row)
        
        # Filter dict to only include fields present in the dataclass
        import inspect
        sig = inspect.signature(cls)
        valid_fields = set(sig.parameters.keys())
        filtered_d = {k: v for k, v in d.items() if k in valid_fields}
        
        # Convert enabled to bool
        if "enabled" in filtered_d and filtered_d["enabled"] is not None:
            filtered_d["enabled"] = bool(filtered_d["enabled"])
            
        return cls(**filtered_d)
