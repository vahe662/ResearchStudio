from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

@dataclass
class Supplier:
    id: Optional[int] = None
    name: str = ""
    website: Optional[str] = None
    country: Optional[str] = None
    currency: Optional[str] = "USD"
    category: Optional[str] = None
    enabled: bool = True
    search_url_template: Optional[str] = None
    product_url_pattern: Optional[str] = None
    notes: Optional[str] = None
    
    # Extraction Rules
    title_selector: Optional[str] = None
    price_selector: Optional[str] = None
    description_selector: Optional[str] = None
    image_selector: Optional[str] = None
    sku_selector: Optional[str] = None
    ingredient_selector: Optional[str] = None
    material_selector: Optional[str] = None
    pagination_selector: Optional[str] = None
    next_page_selector: Optional[str] = None
    
    # Health
    status: Optional[str] = "Unknown"
    last_test: Optional[datetime] = None
    response_time: Optional[float] = None
    products_found: Optional[int] = 0
    error_log: Optional[str] = None
    
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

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
