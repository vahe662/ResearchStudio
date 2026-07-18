from PySide6.QtCore import QObject, Signal


class ListingLoader(QObject):

    progress = Signal(int, dict)
    finished = Signal()

    def __init__(self, service, listings):
        super().__init__()

        self.service = service
        self.listings = listings

    def run(self):

        total = len(self.listings)

        for index, listing in enumerate(self.listings):

            try:

                details = self.service.get_listing_details(
                    listing.listing_url
                )

                self.progress.emit(index, details)

            except Exception as e:

                print(e)

        self.finished.emit()