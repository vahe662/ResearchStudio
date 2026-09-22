import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidgetItem,
    QVBoxLayout,
)

from ui.instrumentation import Instrumentation
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import EnhancedTable, TableFilterWidget, add_help_to_layout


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
        self.table.setSelectionMode(
            QAbstractItemView.ExtendedSelection
        )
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

        self.cleanup_btn = QPushButton("Cleanup Candidates")
        self.cleanup_btn.clicked.connect(
            self.show_cleanup_candidates
        )

        self.open_etsy_btn = QPushButton("Open Etsy")
        self.open_etsy_btn.clicked.connect(
            self.open_selected_etsy
        )

        self.delete_selected_btn = QPushButton("Delete Selected")
        self.delete_selected_btn.setFocusPolicy(Qt.NoFocus)
        self.delete_selected_btn.clicked.connect(
            self.delete_selected
        )

        self.show_all_btn = QPushButton("Show All Listings")
        self.show_all_btn.clicked.connect(self.refresh)

        self.open_etsy_btn.setEnabled(False)
        self.delete_selected_btn.setEnabled(False)
        
        top.addWidget(self.filter_widget)
        top.addWidget(self.refresh_btn)
        top.addWidget(self.cleanup_btn)
        top.addWidget(self.open_etsy_btn)
        top.addWidget(self.delete_selected_btn)
        top.addWidget(self.show_all_btn)
        layout.addLayout(top)
        
        layout.addWidget(self.table)
        self.status=QLabel("Ready")
        layout.addWidget(self.status)


        self.table.itemSelectionChanged.connect(
            self._update_cleanup_buttons
        )
        self._cleanup_mode = False
        self._cleanup_candidates = {}
        self._selected_cleanup_ids = set()
        
    def _update_cleanup_buttons(self):
        selection = self.table.selectionModel()

        selected_ids = set()

        if selection is not None:
            for index in selection.selectedRows():
                item = self.table.item(index.row(), 5)

                if item is not None:
                    listing_id = item.text().strip()

                    if listing_id:
                        selected_ids.add(listing_id)

        self._selected_cleanup_ids = selected_ids

        has_selection = bool(selected_ids)

        self.open_etsy_btn.setEnabled(
            has_selection
        )

        self.delete_selected_btn.setEnabled(
            has_selection
            and self._cleanup_mode
        )

    def show_cleanup_candidates(self):
        if not hasattr(self, "repository"):
            return

        self.status.setText(
            "Loading cleanup candidates..."
        )

        self.cleanup_btn.setEnabled(False)

        self.worker_manager.submit(
            self.repository.get_cleanup_candidates,
            name="cleanup_candidates",
            owner=self,
            generation=self.generation,
            callback=self._on_cleanup_candidates_loaded,
        )

    def _on_cleanup_candidates_loaded(self, candidates):
        self.cleanup_btn.setEnabled(True)

        if not isinstance(candidates, list):
            self.status.setText(
                "Cleanup candidate search failed."
            )
            return

        self._cleanup_mode = True
        self._cleanup_candidates = {
            str(row["listing_id"]): row
            for row in candidates
        }
        self._selected_cleanup_ids = set()

        self.table.blockSignals(True)
        self.table.setUpdatesEnabled(False)
        self.table.setSortingEnabled(False)

        try:
            self.table.clearContents()
            self.table.setRowCount(
                len(candidates)
            )

            for r, row in enumerate(candidates):
                title_item = QTableWidgetItem(
                    row.get("title") or ""
                )

                title_item.setData(
                    Qt.UserRole,
                    row.get("listing_url")
                )

                self.table.setItem(
                    r,
                    0,
                    title_item
                )

                self.table.setItem(
                    r,
                    1,
                    QTableWidgetItem(
                        row.get("shop") or ""
                    )
                )

                price = row.get("price")

                self.table.setItem(
                    r,
                    2,
                    QTableWidgetItem(
                        f"{price:.2f}"
                        if price is not None
                        else ""
                    )
                )

                rating = row.get("rating")

                self.table.setItem(
                    r,
                    3,
                    QTableWidgetItem(
                        str(rating)
                        if rating is not None
                        else ""
                    )
                )

                reviews = row.get("review_count")

                self.table.setItem(
                    r,
                    4,
                    QTableWidgetItem(
                        str(reviews)
                        if reviews is not None
                        else ""
                    )
                )

                self.table.setItem(
                    r,
                    5,
                    QTableWidgetItem(
                        str(row["listing_id"])
                    )
                )

            self.status.setText(
                f"Cleanup Candidates: "
                f"{len(candidates):,}"
            )

        finally:
            self.table.setSortingEnabled(True)
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)

        self._update_cleanup_buttons()

    def open_selected_etsy(self):
        selection = self.table.selectionModel()

        if selection is None:
            return

        rows = selection.selectedRows()

        if not rows:
            return

        row = rows[0].row()

        title_item = self.table.item(
            row,
            0
        )

        if title_item is None:
            return

        url = title_item.data(
            Qt.UserRole
        )

        if not isinstance(url, str):
            return

        if not url.startswith(
            ("http://", "https://")
        ):
            return

        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl

        QDesktopServices.openUrl(
            QUrl(url)
        )

    def delete_selected(self):
        if not self._cleanup_mode:
            return

        selection = self.table.selectionModel()

        if selection is None:
            return

        listing_ids = sorted(
            self._selected_cleanup_ids
        )

        if not listing_ids:
            return

        from PySide6.QtWidgets import QMessageBox

        reply = QMessageBox.question(
            self,
            "Delete Listings",
            (
                f"Delete {len(listing_ids):,} "
                "selected listing(s)?\n\n"
                "This will remove the listing "
                "and its stored price history "
                "and ingredient records."
            ),
            QMessageBox.Yes
            | QMessageBox.No,
            QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        self.status.setText(
            f"Deleting {len(listing_ids):,} listings..."
        )

        self.delete_selected_btn.setEnabled(
            False
        )

        def delete_batch():
            for listing_id in listing_ids:
                self.repository.delete(
                    listing_id
                )

            return len(listing_ids)

        self.worker_manager.submit(
            delete_batch,
            name="cleanup_delete",
            owner=self,
            generation=self.generation,
            callback=self._on_cleanup_delete_finished,
        )

    def _on_cleanup_delete_finished(self, deleted_count):
        self._cleanup_mode = False
        self._cleanup_candidates = {}
        self._selected_cleanup_ids = set()

        self.status.setText(
            f"Deleted {deleted_count:,} listing(s)."
        )

        self.refresh()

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

            total_listings = self.repository.count()
            self.status.setText(
                f"Showing {len(items):,} of {total_listings:,} listings"
            )
            self.logger.info("Finished _on_listings_loaded")
        finally:
            Instrumentation.mark_ui_update_end()
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
