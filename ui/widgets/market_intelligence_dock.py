import os
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QVBoxLayout, QWidget, QLabel, QPushButton, 
    QScrollArea, QFrame, QHeaderView, QHBoxLayout,
    QTableWidgetItem
)
from ui.widgets.base_widgets import StandardDock, EnhancedTable, TableFilterWidget
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation
from database.database import DATABASE

class MarketIntelligenceDock(StandardDock):
    refresh_requested = Signal()

    def __init__(self, repository, parent=None):
        super().__init__("Market Intelligence", parent, help_key="market_intelligence")
        self.repository = repository
        self.setObjectName("marketIntelligenceDock")
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        
        # Sections
        self.db_group = self._create_section("DATABASE")
        self.db_stats = {}
        self._add_stat(self.db_group, "Total Listings", "total_listings")
        self._add_stat(self.db_group, "Total Shops", "total_shops")
        self._add_stat(self.db_group, "Total Ingredients", "total_ingredients")
        self._add_stat(self.db_group, "Total Suppliers", "total_suppliers")
        self.scroll_layout.addWidget(self.db_group)
        
        self.market_group = self._create_section("MARKET")
        self.market_stats = {}
        self._add_stat(self.market_group, "Average Price", "avg_price")
        self._add_stat(self.market_group, "Median Price", "median_price")
        self._add_stat(self.market_group, "Highest Price", "max_price")
        self._add_stat(self.market_group, "Lowest Price", "min_price")
        self._add_stat(self.market_group, "Average Rating", "avg_rating")
        self._add_stat(self.market_group, "Average Reviews", "avg_reviews")
        self.scroll_layout.addWidget(self.market_group)
        
        self.ingredients_group = self._create_section("TOP INGREDIENTS")
        self.ingredients_table = EnhancedTable(0, 3)
        self.ingredients_table.setHorizontalHeaderLabels(["Ingredient", "Count", "%"])
        self.ingredients_table.setFixedHeight(250)
        self.ingredients_group.layout().addWidget(TableFilterWidget(self.ingredients_table))
        self.ingredients_group.layout().addWidget(self.ingredients_table)
        self.scroll_layout.addWidget(self.ingredients_group)
        
        self.shops_group = self._create_section("TOP SHOPS")
        self.shops_table = EnhancedTable(0, 3)
        self.shops_table.setHorizontalHeaderLabels(["Shop", "Listings", "Avg Rating"])
        self.shops_table.setFixedHeight(250)
        self.shops_group.layout().addWidget(TableFilterWidget(self.shops_table))
        self.shops_group.layout().addWidget(self.shops_table)
        self.scroll_layout.addWidget(self.shops_group)
        
        self.health_group = self._create_section("SCRAPER HEALTH")
        self.health_stats = {}
        self._add_stat(self.health_group, "Last Crawl", "last_crawl")
        self._add_stat(self.health_group, "Total Crawls", "total_crawls")
        self._add_stat(self.health_group, "Successful Downloads", "successful_downloads")
        self._add_stat(self.health_group, "Failed Downloads", "failed_downloads")
        self._add_stat(self.health_group, "Database Size", "db_size")
        self.scroll_layout.addWidget(self.health_group)
        
        self.scroll_layout.addStretch()
        self.scroll.setWidget(self.scroll_content)
        self.main_layout.addWidget(self.scroll)
        
        self.refresh_button = QPushButton("Refresh Dashboard")
        self.refresh_button.clicked.connect(self.refresh)
        self.main_layout.addWidget(self.refresh_button)
        
    def _add_stat(self, group, label_text, key):
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 2, 0, 2)
        lbl = QLabel(label_text)
        val = QLabel("0")
        val.setAlignment(Qt.AlignRight)
        row_layout.addWidget(lbl)
        row_layout.addWidget(val)
        group.layout().addWidget(row)
        
        # Store the value label by its key in the group's specific dict
        if group == self.db_group: self.db_stats[key] = val
        elif group == self.market_group: self.market_stats[key] = val
        elif group == self.health_group: self.health_stats[key] = val
        
    @Instrumentation.trace
    def refresh(self):
        super().refresh()
        if not self._active:
            return
        self.set_loading(True)
        self.worker_manager.submit(
            self.repository.get_market_intelligence_stats,
            name="market_intel_stats",
            owner=self,
            generation=self.generation,
            callback=self._on_stats_loaded,
            error_callback=lambda e: self.set_loading(False)
        )

    @Instrumentation.trace
    def _on_stats_loaded(self, stats):
        if not self.db_stats: return
        try:
            # Update DB Section
            self.db_stats["total_listings"].setText(str(stats["database"]["total_listings"]))
            self.db_stats["total_shops"].setText(str(stats["database"]["total_shops"]))
            self.db_stats["total_ingredients"].setText(str(stats["database"]["total_ingredients"]))
            self.db_stats["total_suppliers"].setText(str(stats["database"]["total_suppliers"]))
            
            # Update Market Section
            m = stats["market"]
            self.market_stats["avg_price"].setText(f"${m['avg_price']:.2f}")
            self.market_stats["median_price"].setText(f"${m['median_price']:.2f}")
            self.market_stats["max_price"].setText(f"${m['max_price']:.2f}")
            self.market_stats["min_price"].setText(f"${m['min_price']:.2f}")
            self.market_stats["avg_rating"].setText(f"{m['avg_rating']:.2f}")
            self.market_stats["avg_reviews"].setText(f"{m['avg_reviews']:.1f}")
            
            # Refresh tables sequentially for simplicity or use more workers
            self.worker_manager.submit(
                self.repository.get_top_ingredients_stats,
                name="market_intel_ing",
                owner=self,
                generation=self.generation,
                callback=self._on_ingredients_loaded
            )
            
            self.worker_manager.submit(
                self.repository.get_top_shops_stats,
                name="market_intel_shops",
                owner=self,
                generation=self.generation,
                callback=self._on_shops_loaded
            )
            
            # Update Scraper Health
            h = stats["health"]
            self.health_stats["last_crawl"].setText(str(h["last_crawl"]))
            self.health_stats["total_crawls"].setText(str(h["total_crawls"]))
            self.health_stats["successful_downloads"].setText(str(h["success"]))
            self.health_stats["failed_downloads"].setText(str(h["failed"]))
            self.health_stats["db_size"].setText(h["db_size"])
            
        except Exception as e:
            print(f"Error updating Market Intelligence UI: {e}")
        finally:
            self.set_loading(False)

    @Instrumentation.trace
    def _on_ingredients_loaded(self, ingredients):
        if not self.ingredients_table: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "MarketIntelIngTable")
            self.ingredients_table.blockSignals(True)
            self.ingredients_table.setUpdatesEnabled(False)
            
            header = self.ingredients_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.ingredients_table.setSortingEnabled(False)
            
            row_count_start = time.time()
            self.ingredients_table.setRowCount(len(ingredients))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, ing in enumerate(ingredients):
                self.ingredients_table.setItem(i, 0, QTableWidgetItem(ing["name"]))
                self.ingredients_table.setItem(i, 1, QTableWidgetItem(str(ing["count"])))
                self.ingredients_table.setItem(i, 2, QTableWidgetItem(f"{ing['percentage']:.1f}%"))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            self.ingredients_table.setSortingEnabled(True)
            self.ingredients_table.setUpdatesEnabled(True)
            self.ingredients_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "MarketIntelIngTable", 
                len(ingredients), 3, 
                row_count_duration, 
                set_item_duration, 
                0, # sorting time not explicitly measured here
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.ingredients_table.setUpdatesEnabled(True)
            self.ingredients_table.blockSignals(False)

    @Instrumentation.trace
    def _on_shops_loaded(self, shops):
        if not self.shops_table: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "MarketIntelShopsTable")
            self.shops_table.blockSignals(True)
            self.shops_table.setUpdatesEnabled(False)
            
            header = self.shops_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.shops_table.setSortingEnabled(False)
            
            row_count_start = time.time()
            self.shops_table.setRowCount(len(shops))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, shop in enumerate(shops):
                shop_name = shop.get("name", "")
                item = QTableWidgetItem(shop_name)
                if shop_name:
                    safe_shop = str(shop_name).strip().replace(" ", "-")
                    item.setData(Qt.UserRole, f"https://www.etsy.com/shop/{safe_shop}")
                self.shops_table.setItem(i, 0, item)
                self.shops_table.setItem(i, 1, QTableWidgetItem(str(shop["count"])))
                self.shops_table.setItem(i, 2, QTableWidgetItem(f"{shop['rating']:.2f}"))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            self.shops_table.setSortingEnabled(True)
            self.shops_table.setUpdatesEnabled(True)
            self.shops_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "MarketIntelShopsTable", 
                len(shops), 3, 
                row_count_duration, 
                set_item_duration, 
                0, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.shops_table.setUpdatesEnabled(True)
            self.shops_table.blockSignals(False)
