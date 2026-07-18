from PySide6.QtCore import QObject, Signal


class ListingLoader(QObject):

    progress = Signal(int, dict)
    finished = Signal()

    def __init__(self, service, listings):
        super().__init__()

        self.service = service
        self.listings = listings

    def run(self):

        for index, listing in enumerate(self.listings):

            try:

                # ---------------------------------------------
                # Already cached?
                # ---------------------------------------------
                #
                # If the listing already has a description or
                # ingredients, we assume we've downloaded the
                # detail page before.
                #

                if (
                        listing.description
                        or listing.ingredients
                        or listing.materials
                ):

                    print(
                        f"[DETAIL CACHE] {listing.listing_id}"
                    )

                    details = {

                        "title": listing.title,
                        "price": listing.price,
                        "price_min": listing.price_min,
                        "price_max": listing.price_max,
                        "currency": listing.currency,

                        "shop": listing.shop,

                        "rating": listing.rating,
                        "review_count": listing.review_count,

                        "description": listing.description,

                        "ingredients": listing.ingredients,
                        "materials": listing.materials,

                        "bestseller": listing.bestseller,
                        "etsy_pick": listing.etsy_pick,

                    }

                else:

                    print(
                        f"[DOWNLOAD] {listing.listing_id}"
                    )

                    details = self.service.get_listing_details(
                        listing.listing_url
                    )

                self.progress.emit(index, details)

            except Exception as e:

                print(e)

        self.finished.emit()