from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import EnhancedTable, TableFilterWidget, add_help_to_layout
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation

class NumericTableItem(QTableWidgetItem):
    def __init__(self, text, value):
        super().__init__(text)
        self.setData(Qt.UserRole, value if value is not None else -1)

    def __lt__(self, other):
        return self.data(Qt.UserRole) < other.data(Qt.UserRole)


class ShopsPage(BasePage):
    HEADERS = [
        "Shop Name", "Products", "Average Price", "Average Rating",
        "Total Reviews", "Lowest Price", "Highest Price",
    ]

    def __init__(self, repository):
        super().__init__()
        self.repository = repository

        layout = QVBoxLayout(self)
        add_help_to_layout(layout, "shops", "Shops")

        controls = QHBoxLayout()
        self.table = EnhancedTable(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for column in range(1, len(self.HEADERS)):
            header.setSectionResizeMode(column, QHeaderView.Interactive)
            self.table.setColumnWidth(column, 100)
            
        self.filter_widget = TableFilterWidget(self.table)
        self.refresh_button = QPushButton("Refresh")
        controls.addWidget(self.filter_widget)
        controls.addWidget(self.refresh_button)
        layout.addLayout(controls)
        
        layout.addWidget(self.table)

        self.details = QLabel("Select a shop to see its top listings, ingredients, and keywords.")
        self.details.setWordWrap(True)
        layout.addWidget(self.details)

        self.status = QLabel("Ready")
        layout.addWidget(self.status)

        self.refresh_button.clicked.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.show_details)
        # self.refresh() - removed to prevent double refresh on load

    @staticmethod
    def _money(value):
        return f"${value:.2f}" if value is not None else "—"

    @staticmethod
    def _rating(value):
        return f"{value:.2f}" if value is not None else "—"

    def refresh(self):
        super().refresh()

        self.status.setText("Loading shops...")
        self.worker_manager.submit(
            self.repository.get_all, 
            "",
            name="shops_load",
            owner=self,
            generation=self.generation,
            callback=self._on_shops_loaded
        )

    @Instrumentation.trace
    def _on_shops_loaded(self, shops):
        self.logger.info("Entering _on_shops_loaded")
        if not self.table:
            self.logger.warning("Table is invalid, skipping")
            return
            
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "ShopsTable")
            self.table.blockSignals(True)
            self.table.setUpdatesEnabled(False)
            
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.table.setRowCount(len(shops))
            row_count_duration = (time.time() - row_count_start) * 1000

            set_item_start = time.time()
            for row_index, shop in enumerate(shops):
                shop_name = shop["shop_name"]
                shop_item = QTableWidgetItem(shop_name)
                if shop_name:
                    safe_shop = str(shop_name).strip().replace(" ", "-")
                    shop_item.setData(Qt.UserRole, f"https://www.etsy.com/shop/{safe_shop}")

                values = [
                    shop_item,
                    NumericTableItem(str(shop["product_count"]), shop["product_count"]),
                    NumericTableItem(self._money(shop["average_price"]), shop["average_price"]),
                    NumericTableItem(self._rating(shop["average_rating"]), shop["average_rating"]),
                    NumericTableItem(f"{shop['total_reviews']:,}", shop["total_reviews"]),
                    NumericTableItem(self._money(shop["lowest_price"]), shop["lowest_price"]),
                    NumericTableItem(self._money(shop["highest_price"]), shop["highest_price"]),
                ]
                for column, item in enumerate(values):
                    self.table.setItem(row_index, column, item)
            
            set_item_duration = (time.time() - set_item_start) * 1000

            header.setSectionResizeMode(0, QHeaderView.Stretch)
            for column in range(1, len(self.HEADERS)):
                header.setSectionResizeMode(column, QHeaderView.Interactive)

            sort_restore_start = time.time()
            self.table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000

            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "ShopsTable", 
                len(shops), len(self.HEADERS), 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
            
            self.status.setText(f"{len(shops)} shops shown")
            self.logger.info("Finished _on_shops_loaded")
        finally:
            Instrumentation.mark_ui_update_end()
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)

    @Instrumentation.trace
    def show_details(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None:
            return
        
        self.worker_manager.submit(
            self.repository.get_details, 
            item.text(),
            name="shop_details",
            owner=self,
            generation=self.generation,
            callback=self._on_details_loaded
        )

    @Instrumentation.trace
    def _on_details_loaded(self, detail):
        ingredients = ", ".join(name for name, _ in detail["ingredients"]) or "No ingredient data"
        keywords = ", ".join(name for name, _ in detail["keywords"]) or "No keyword data"
        best = ", ".join(row["title"] for row in detail["listings"][:3]) or "No listings"
        self.details.setText(f"Top ingredients: {ingredients}\nTop keywords: {keywords}\nBest performing listings: {best}")
