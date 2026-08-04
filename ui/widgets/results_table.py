import logging
from PySide6.QtCore import Signal, Qt, QUrl, QSortFilterProxyModel
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMenu, QInputDialog
from PySide6.QtWidgets import (
    QTableView,
    QHeaderView,
)
from ui.utils import open_etsy_url
from ui.instrumentation import Instrumentation
from ui.models.listing_model import ListingTableModel

LOGGER = logging.getLogger(__name__)


class ResultsTable(QTableView):

    productSelected = Signal(object)
    blacklistRequested = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.last_products_ids = []
        
        self.source_model = ListingTableModel()
        self.proxy_model = QSortFilterProxyModel()
        self.proxy_model.setSourceModel(self.source_model)
        self.setModel(self.proxy_model)
        
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QTableView.SelectRows)
        self.setSelectionMode(QTableView.SingleSelection)
        self.setAlternatingRowColors(True)

        self.setup_table()
        self.selectionModel().selectionChanged.connect(self.on_selection_changed)
        self.doubleClicked.connect(self.on_item_double_clicked)

    def setup_table(self):
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in range(1, 6):
            header.setSectionResizeMode(i, QHeaderView.Interactive)

        self.setColumnWidth(1, 80)
        self.setColumnWidth(2, 200)
        self.setColumnWidth(3, 60)
        self.setColumnWidth(4, 80)
        self.setColumnWidth(5, 100)

    def append_products(self, products):
        """Append products to the model."""
        if not products:
            return []
            
        self.source_model.append_listings(products)
        
        if not hasattr(self, 'last_products_ids'): self.last_products_ids = []
        self.last_products_ids.extend([p.listing_id for p in products])
        
        return []

    def load_products(self, products):
        Instrumentation.record_search_timing("T4")
        
        # INSTRUMENTATION
        import threading
        print(f"[TIMELINE] Global | Thread: {threading.current_thread().name} | Gen: N/A | TS: {time.time()} | ACTION: ResultsTable.load_products | Row Count: {len(products)}")
        
        current_ids = [p.listing_id for p in products]
        if current_ids == self.last_products_ids:
            LOGGER.info("ResultsTable.load_products - SKIP: Product set identical")
            return []
            
        self.last_products_ids = current_ids
        LOGGER.info("ResultsTable.load_products START")
        
        import time
        start_time = time.time()
        
        try:
            self.source_model.set_listings(products)
            Instrumentation.record_search_timing("T5")
            
            duration = time.time() - start_time
            LOGGER.info(f"Populate ResultsTable: {len(products)} rows total {duration:.4f}s")
            
            LOGGER.info("ResultsTable.load_products END")
            return []
        except Exception as e:
            LOGGER.error(f"Error in load_products: {e}")
            return []

    def paintEvent(self, event):
        super().paintEvent(event)
        Instrumentation.record_search_timing("T6")

    def on_item_double_clicked(self, index):
        source_index = self.proxy_model.mapToSource(index)
        product = self.source_model.get_listing(source_index.row())
        if product:
            url = getattr(product, 'listing_url', None)
            listing_id = getattr(product, 'listing_id', None)
            open_etsy_url(url=url, listing_id=listing_id)

    def on_selection_changed(self, selected, deselected):
        indexes = selected.indexes()
        if not indexes:
            return
            
        index = indexes[0]
        source_index = self.proxy_model.mapToSource(index)
        product = self.source_model.get_listing(source_index.row())

        if product is not None:
            self.productSelected.emit(product)

    def currentRow(self):
        """Compatibility for MainWindow."""
        index = self.currentIndex()
        if index.isValid():
            return index.row()
        return -1

    def setRowCount(self, count):
        """Compatibility for MainWindow."""
        if count == 0:
            self.source_model.clear()
            self.last_products_ids = []

    def contextMenuEvent(self, event):
        index = self.indexAt(event.pos())
        if not index.isValid():
            return
            
        source_index = self.proxy_model.mapToSource(index)
        product = self.source_model.get_listing(source_index.row())
        if product is None:
            return
            
        menu = QMenu(self)
        open_action = menu.addAction("Open Etsy")
        hide_listing = menu.addAction("Hide listing")
        hide_shop = menu.addAction("Hide shop")
        blacklist_keyword = menu.addAction("Blacklist keyword…")
        blacklist_category = menu.addAction("Blacklist category…")
        action = menu.exec(event.globalPos())
        
        if action == open_action:
            url = getattr(product, 'listing_url', None)
            listing_id = getattr(product, 'listing_id', None)
            open_etsy_url(url=url, listing_id=listing_id)
        elif action == hide_listing:
            self.blacklistRequested.emit("listing", product.listing_id)
        elif action == hide_shop and product.shop:
            self.blacklistRequested.emit("shop", product.shop)
        elif action == blacklist_keyword:
            value, accepted = QInputDialog.getText(self, "Blacklist Keyword", "Keyword or phrase:")
            if accepted and value.strip():
                self.blacklistRequested.emit("keyword", value.strip())
        elif action == blacklist_category:
            value, accepted = QInputDialog.getText(
                self, "Blacklist Category", "Category:", text=getattr(product, 'category', "") or ""
            )
            if accepted and value.strip():
                self.blacklistRequested.emit("category", value.strip())
