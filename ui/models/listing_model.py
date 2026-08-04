from PySide6.QtCore import QAbstractTableModel, Qt, Signal, QModelIndex
import logging

class ListingTableModel(QAbstractTableModel):
    def __init__(self, listings=None):
        super().__init__()
        self._listings = listings or []
        self._headers = ["Title", "Price", "Shop", "Rating", "Reviews", "Listing ID"]

    def rowCount(self, parent=None):
        return len(self._listings)

    def columnCount(self, parent=None):
        return len(self._headers)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._listings)):
            return None

        listing = self._listings[index.row()]
        col = index.column()

        if role == Qt.DisplayRole:
            if col == 0:
                return listing.title or f"Discovered ID: {listing.listing_id}"
            elif col == 1:
                return f"${listing.price:.2f}" if listing.price > 0 else "---"
            elif col == 2:
                return listing.shop or "---"
            elif col == 3:
                return f"{listing.rating:.1f}" if listing.rating > 0 else "---"
            elif col == 4:
                return str(listing.review_count) if listing.review_count > 0 else "---"
            elif col == 5:
                return str(listing.listing_id)

        if role == Qt.UserRole:
            return listing

        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self._headers[section]
        return None

    def set_listings(self, listings):
        self.beginResetModel()
        self._listings = listings
        self.endResetModel()

    def append_listings(self, listings):
        if not listings:
            return
        start_row = len(self._listings)
        self.beginInsertRows(QModelIndex(), start_row, start_row + len(listings) - 1)
        self._listings.extend(listings)
        self.endInsertRows()

    def update_row(self, row):
        if 0 <= row < len(self._listings):
            self.dataChanged.emit(self.index(row, 0), self.index(row, self.columnCount() - 1))

    def clear(self):
        self.beginResetModel()
        self._listings = []
        self.endResetModel()

    def get_listing(self, row):
        if 0 <= row < len(self._listings):
            return self._listings[row]
        return None
