from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)


class ResultsTable(QTableWidget):

    productSelected = Signal(object)

    def __init__(self):
        super().__init__()

        self.setup_table()

        self.itemSelectionChanged.connect(self.on_selection_changed)

    def setup_table(self):

        self.setColumnCount(6)

        self.setHorizontalHeaderLabels([
            "Title",
            "Price",
            "Shop",
            "Rating",
            "Reviews",
            "Listing ID"
        ])

        self.setSortingEnabled(True)

        header = self.horizontalHeader()

        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Interactive)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        header.setSectionResizeMode(4, QHeaderView.Interactive)
        header.setSectionResizeMode(5, QHeaderView.Interactive)

        self.setColumnWidth(1, 80)
        self.setColumnWidth(2, 200)
        self.setColumnWidth(3, 60)
        self.setColumnWidth(4, 80)
        self.setColumnWidth(5, 100)

    def load_products(self, products):
        try:
            self.blockSignals(True)
            self.setUpdatesEnabled(False)
            
            header = self.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.setSortingEnabled(False)
            self.clearContents()
            self.setRowCount(len(products))

            for row, product in enumerate(products):
                item = QTableWidgetItem(product.title)
                item.setData(Qt.UserRole, product)
                self.setItem(row, 0, item)
                self.setItem(row, 1, QTableWidgetItem(f"${product.price:.2f}"))
                self.setItem(row, 2, QTableWidgetItem(product.shop))
                self.setItem(row, 3, QTableWidgetItem(str(product.rating)))
                self.setItem(row, 4, QTableWidgetItem(str(product.review_count)))
                self.setItem(row, 5, QTableWidgetItem(product.listing_id))
            
            header.setSectionResizeMode(0, QHeaderView.Stretch)
            for column in range(1, 6):
                header.setSectionResizeMode(column, QHeaderView.Interactive)
                
            self.setSortingEnabled(True)
        finally:
            self.setUpdatesEnabled(True)
            self.blockSignals(False)

    def on_selection_changed(self):

        item = self.item(self.currentRow(), 0)

        if item is None:
            return

        product = item.data(Qt.UserRole)

        if product is not None:
            self.productSelected.emit(product)
