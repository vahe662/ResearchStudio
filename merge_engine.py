import logging
from typing import List
from etsy_models.listing import Listing

logger = logging.getLogger(__name__)

class MergeEngine:
    def __init__(self):
        self.stats = {
            "total_merges": 0,
            "total_updates": 0,
            "total_new": 0,
            "field_overwrites": 0
        }

    def merge(self, base_listings: List[Listing], hydrated_listings: List[Listing]) -> List[Listing]:
        """
        Merges hydrated listing data into the base list of discovered listings.
        Prefers hydrated fields when they are more complete.
        """
        self.stats["total_merges"] += 1
        # Create a map for quick lookup
        merged_map = {l.listing_id: l for l in base_listings}
        
        new_count = 0
        update_count = 0
        
        for h_listing in hydrated_listings:
            lid = h_listing.listing_id
            if lid in merged_map:
                # Update existing listing with hydrated data
                existing = merged_map[lid]
                overwrites = self._update_listing(existing, h_listing)
                update_count += 1
                self.stats["field_overwrites"] += overwrites
            else:
                # This might be an ad or a listing not seen in the initial pass
                merged_map[lid] = h_listing
                new_count += 1
                
        self.stats["total_new"] += new_count
        self.stats["total_updates"] += update_count
        
        logger.info(f"Merge complete: {update_count} updated, {new_count} new listings added. Global Overwrites: {self.stats['field_overwrites']}")
        return list(merged_map.values())

    def _update_listing(self, target: Listing, source: Listing) -> int:
        """
        Updates target listing with source data.
        Prefers non-empty/non-zero values from source.
        Returns count of fields updated.
        """
        overwrites = 0
        # Basic fields
        if source.title and (not target.title or len(source.title) > len(target.title)):
            target.title = source.title
            overwrites += 1
            
        if source.price > 0 and source.price != target.price:
            target.price = source.price
            overwrites += 1
            
        if source.shop and not target.shop:
            target.shop = source.shop
            overwrites += 1
            
        if source.rating > 0 and source.rating != target.rating:
            target.rating = source.rating
            overwrites += 1
            
        if source.review_count > 0 and source.review_count != target.review_count:
            target.review_count = source.review_count
            overwrites += 1
            
        if source.image_url and not target.image_url:
            target.image_url = source.image_url
            overwrites += 1
            
        # Flags
        if source.bestseller and not target.bestseller:
            target.bestseller = True
            overwrites += 1
        if source.etsy_pick and not target.etsy_pick:
            target.etsy_pick = True
            overwrites += 1
            
        # If it was hydrated, it might still be a shadow listing in terms of its origin
        # but now it has data.
        if hasattr(source, 'is_shadow') and source.is_shadow and not getattr(target, 'is_shadow', False):
             target.is_shadow = True
             overwrites += 1
             
        return overwrites
