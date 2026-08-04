from PySide6.QtCore import Qt
import time
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QLabel,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)

from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import EnhancedTable, TableFilterWidget, add_help_to_layout
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation

class ListingsPage(BasePage):
    def __init__(self):
        super().__init__()
        layout=QVBoxLayout(self)
        add_help_to_layout(layout, "listings", "Listings")
        top=QHBoxLayout()
        
        self.table=EnhancedTable(0,6)
        self.table.setHorizontalHeaderLabels(["Title","Shop","Price","Rating","Reviews","Listing ID"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Interactive)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        header.setSectionResizeMode(4, QHeaderView.Interactive)
        header.setSectionResizeMode(5, QHeaderView.Interactive)
        
        self.table.setColumnWidth(2, 80)
        self.table.setColumnWidth(3, 60)
        self.table.setColumnWidth(4, 80)
        self.table.setColumnWidth(5, 100)
        
        self.filter_widget = TableFilterWidget(self.table)
        self.refresh_btn=QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh)
        
        top.addWidget(self.filter_widget)
        top.addWidget(self.refresh_btn)
        layout.addLayout(top)
        
        layout.addWidget(self.table)
        self.status=QLabel("Ready")
        layout.addWidget(self.status)
        
    def load_from_repository(self,repo):
        self.repository = repo
        # self.refresh() - removed to prevent double refresh on load

    def refresh(self):
        if not hasattr(self, "repository"):
            return
            
        super().refresh()

        # INSTRUMENTATION
        import threading
        print(f"[TIMELINE] Global | Thread: {threading.current_thread().name} | Gen: {self.generation} | TS: {time.time()} | ACTION: ListingsPage.refresh ENTERED")

        self.status.setText("Loading listings...")
        self.worker_manager.submit(
            self.repository.get_all,
            name="listings_load",
            owner=self,
            generation=self.generation,
            callback=self._on_listings_loaded
        )

    @Instrumentation.trace
    def _on_listings_loaded(self, items):
        # INSTRUMENTATION
        import threading
        print(f"[TIMELINE] Global | Thread: {threading.current_thread().name} | Gen: {self.generation} | TS: {time.time()} | ACTION: ListingsPage._on_listings_loaded ENTERED | Row Count: {len(items)}")
        
        self.logger.info("Entering _on_listings_loaded")
        if not self.table:
            self.logger.warning("Table is invalid, skipping")
            return
            
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "ListingsTable")
            self.table.blockSignals(True)
            self.table.setUpdatesEnabled(False)
            
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            # INSTRUMENTATION
            print(f"[TIMELINE] Global | Thread: {threading.current_thread().name} | Gen: {self.generation} | TS: {time.time()} | ACTION: Clearing Table Contents | Who: ListingsPage._on_listings_loaded")
            
            self.table.clearContents()
            
            row_count_start = time.time()
            self.table.setRowCount(len(items))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for r,l in enumerate(items):
                # Store listing URL in UserRole of column 0 for context menu
                title_item = QTableWidgetItem(l.title or "")
                title_item.setData(Qt.UserRole, l.listing_url)
                self.table.setItem(r, 0, title_item)
                
                # Store shop URL in UserRole of column 1
                shop_item = QTableWidgetItem(l.shop or "")
                if l.shop:
                    safe_shop = str(l.shop).strip().replace(" ", "-")
                    shop_item.setData(Qt.UserRole, f"https://www.etsy.com/shop/{safe_shop}")
                self.table.setItem(r, 1, shop_item)
                
                self.table.setItem(r, 2, QTableWidgetItem(f"{l.price:.2f}" if l.price is not None else ""))
                self.table.setItem(r, 3, QTableWidgetItem(str(l.rating or "")))
                self.table.setItem(r, 4, QTableWidgetItem(str(l.review_count or "")))
                self.table.setItem(r, 5, QTableWidgetItem(str(l.listing_id)))
            
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(0, QHeaderView.Stretch)
            header.setSectionResizeMode(1, QHeaderView.Stretch)
            header.setSectionResizeMode(2, QHeaderView.Interactive)
            header.setSectionResizeMode(3, QHeaderView.Interactive)
            header.setSectionResizeMode(4, QHeaderView.Interactive)
            header.setSectionResizeMode(5, QHeaderView.Interactive)
            
            sort_restore_start = time.time()
            self.table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "ListingsTable", 
                len(items), 6, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
            
            self.status.setText(f"{len(items)} listings loaded")
            self.logger.info("Finished _on_listings_loaded")
        finally:
            Instrumentation.mark_ui_update_end()
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
