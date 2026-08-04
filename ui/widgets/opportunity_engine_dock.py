from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QVBoxLayout, QWidget, QLabel, QScrollArea, QFrame, QHBoxLayout, QTableWidgetItem, QHeaderView
)
from ui.widgets.base_widgets import StandardDock, EnhancedTable, TableFilterWidget
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation

class OpportunityEngineDock(StandardDock):
    def __init__(self, service, parent=None):
        super().__init__("Opportunity Engine", parent, help_key="opportunity_engine")
        self.service = service
        self.worker_manager = WorkerManager.instance()
        self.setObjectName("opportunityEngineDock")
        self.setMinimumWidth(600)
        self.current_top_opps = []
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        
        # 1. TOP OPPORTUNITIES
        self.top_opps_group = self._create_section("TOP OPPORTUNITIES", color="#1abc9c")
        self.top_opps_table = EnhancedTable(0, 8)
        self.top_opps_table.setHorizontalHeaderLabels([
            "Score", "Keyword", "Category", "Competition", 
            "Avg Price", "Avg Rating", "Avg Reviews", "Listings Found"
        ])
        self.top_opps_table.setFixedHeight(250)
        self.top_opps_group.layout().addWidget(TableFilterWidget(self.top_opps_table))
        self.top_opps_group.layout().addWidget(self.top_opps_table)
        self.scroll_layout.addWidget(self.top_opps_group)
        
        # 2. INGREDIENT OPPORTUNITIES
        self.ing_opps_group = self._create_section("INGREDIENT OPPORTUNITIES", color="#1abc9c")
        self.ing_opps_table = EnhancedTable(0, 5)
        self.ing_opps_table.setHorizontalHeaderLabels([
            "Ingredient", "Competition", "Avg Price", "Avg Rating", "Trending"
        ])
        self.ing_opps_table.setFixedHeight(200)
        self.ing_opps_group.layout().addWidget(TableFilterWidget(self.ing_opps_table))
        self.ing_opps_group.layout().addWidget(self.ing_opps_table)
        self.scroll_layout.addWidget(self.ing_opps_group)
        
        # 3. PRICE OPPORTUNITIES
        self.price_opps_group = self._create_section("PRICE OPPORTUNITIES", color="#1abc9c")
        self.price_opps_table = EnhancedTable(0, 4)
        self.price_opps_table.setHorizontalHeaderLabels([
            "Price Range", "Competition", "Avg Rating", "Total Reviews"
        ])
        self.price_opps_table.setFixedHeight(150)
        self.price_opps_group.layout().addWidget(self.price_opps_table)
        self.scroll_layout.addWidget(self.price_opps_group)
        
        # 4. SHOP OPPORTUNITIES
        self.shop_opps_group = self._create_section("SHOP OPPORTUNITIES", color="#1abc9c")
        self.shop_opps_table = EnhancedTable(0, 5)
        self.shop_opps_table.setHorizontalHeaderLabels([
            "Shop", "Catalog Size", "Avg Price", "Avg Rating", "Total Reviews"
        ])
        self.shop_opps_table.setFixedHeight(200)
        self.shop_opps_group.layout().addWidget(TableFilterWidget(self.shop_opps_table))
        self.shop_opps_group.layout().addWidget(self.shop_opps_table)
        self.scroll_layout.addWidget(self.shop_opps_group)
        
        # 5. SUMMARY
        self.summary_group = self._create_section("SUMMARY", color="#1abc9c")
        self.summary_text = QLabel("No analysis available yet.")
        self.summary_text.setWordWrap(True)
        self.summary_text.setStyleSheet("font-style: italic; padding: 10px; background: #f9f9f9; border-radius: 4px;")
        self.summary_group.layout().addWidget(self.summary_text)
        self.scroll_layout.addWidget(self.summary_group)
        
        self.scroll_layout.addStretch()
        self.scroll.setWidget(self.scroll_content)
        self.main_layout.addWidget(self.scroll)
        
    def refresh(self):
        super().refresh()
        if not self._active:
            return
        self.set_loading(True)
        self.worker_manager.submit(
            self.service.get_top_opportunities,
            name="opp_engine_top",
            owner=self,
            generation=self.generation,
            callback=self._on_top_opps_loaded,
            error_callback=lambda e: self.set_loading(False)
        )

    @Instrumentation.trace
    def _on_top_opps_loaded(self, top_opps):
        self.logger.info("Entering _on_top_opps_loaded")
        if not self.top_opps_table: return
        self.current_top_opps = top_opps
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "TopOppsTable")
            self.top_opps_table.blockSignals(True)
            self.top_opps_table.setUpdatesEnabled(False)
            
            header = self.top_opps_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.top_opps_table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.top_opps_table.setRowCount(len(top_opps))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, o in enumerate(top_opps):
                self.top_opps_table.setItem(i, 0, QTableWidgetItem(f"{o['score']:.1f}"))
                self.top_opps_table.setItem(i, 1, QTableWidgetItem(o['keyword']))
                self.top_opps_table.setItem(i, 2, QTableWidgetItem(o['category']))
                self.top_opps_table.setItem(i, 3, QTableWidgetItem(str(o['competition'])))
                self.top_opps_table.setItem(i, 4, QTableWidgetItem(f"${o['avg_price']:.2f}"))
                self.top_opps_table.setItem(i, 5, QTableWidgetItem(f"{o['avg_rating']:.2f}"))
                self.top_opps_table.setItem(i, 6, QTableWidgetItem(f"{o['avg_reviews']:.1f}"))
                self.top_opps_table.setItem(i, 7, QTableWidgetItem(str(o['competition'])))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            sort_restore_start = time.time()
            self.top_opps_table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.top_opps_table.setUpdatesEnabled(True)
            self.top_opps_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "TopOppsTable", 
                len(top_opps), 8, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.top_opps_table.setUpdatesEnabled(True)
            self.top_opps_table.blockSignals(False)
        
        # Chain other workers
        self.worker_manager.submit(
            self.service.get_ingredient_opportunities,
            name="opp_engine_ing",
            owner=self,
            generation=self.generation,
            callback=self._on_ing_opps_loaded
        )
        
        self.worker_manager.submit(
            self.service.get_price_opportunities,
            name="opp_engine_price",
            owner=self,
            generation=self.generation,
            callback=self._on_price_opps_loaded
        )
        
        self.worker_manager.submit(
            self.service.get_shop_opportunities,
            name="opp_engine_shops",
            owner=self,
            generation=self.generation,
            callback=self._on_shop_opps_loaded
        )

    @Instrumentation.trace
    def _on_ing_opps_loaded(self, ing_opps):
        self.logger.info("Entering _on_ing_opps_loaded")
        if not self.ing_opps_table: return
        self.current_ing_opps = ing_opps
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "IngOppsTable")
            self.ing_opps_table.blockSignals(True)
            self.ing_opps_table.setUpdatesEnabled(False)
            
            header = self.ing_opps_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.ing_opps_table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.ing_opps_table.setRowCount(len(ing_opps))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, o in enumerate(ing_opps):
                self.ing_opps_table.setItem(i, 0, QTableWidgetItem(o['name']))
                self.ing_opps_table.setItem(i, 1, QTableWidgetItem(str(o['competition'])))
                self.ing_opps_table.setItem(i, 2, QTableWidgetItem(f"${o['avg_price']:.2f}"))
                self.ing_opps_table.setItem(i, 3, QTableWidgetItem(f"{o['avg_rating']:.2f}"))
                self.ing_opps_table.setItem(i, 4, QTableWidgetItem("Yes" if o['trending'] else "No"))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            sort_restore_start = time.time()
            self.ing_opps_table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.ing_opps_table.setUpdatesEnabled(True)
            self.ing_opps_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "IngOppsTable", 
                len(ing_opps), 5, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.ing_opps_table.setUpdatesEnabled(True)
            self.ing_opps_table.blockSignals(False)
        self._check_all_loaded()

    @Instrumentation.trace
    def _on_price_opps_loaded(self, price_opps):
        self.logger.info("Entering _on_price_opps_loaded")
        if not self.price_opps_table: return
        self.current_price_opps = price_opps
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "PriceOppsTable")
            self.price_opps_table.blockSignals(True)
            self.price_opps_table.setUpdatesEnabled(False)
            
            header = self.price_opps_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.price_opps_table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.price_opps_table.setRowCount(len(price_opps))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, o in enumerate(price_opps):
                self.price_opps_table.setItem(i, 0, QTableWidgetItem(o['range']))
                self.price_opps_table.setItem(i, 1, QTableWidgetItem(str(o['competition'])))
                self.price_opps_table.setItem(i, 2, QTableWidgetItem(f"{o['rating']:.2f}"))
                self.price_opps_table.setItem(i, 3, QTableWidgetItem(str(o['reviews'])))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            sort_restore_start = time.time()
            self.price_opps_table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.price_opps_table.setUpdatesEnabled(True)
            self.price_opps_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "PriceOppsTable", 
                len(price_opps), 4, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.price_opps_table.setUpdatesEnabled(True)
            self.price_opps_table.blockSignals(False)
        self._check_all_loaded()

    @Instrumentation.trace
    def _on_shop_opps_loaded(self, shop_opps):
        self.logger.info("Entering _on_shop_opps_loaded")
        if not self.shop_opps_table: return
        self.current_shop_opps = shop_opps
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "ShopOppsTable")
            self.shop_opps_table.blockSignals(True)
            self.shop_opps_table.setUpdatesEnabled(False)
            
            header = self.shop_opps_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.shop_opps_table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.shop_opps_table.setRowCount(len(shop_opps))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, o in enumerate(shop_opps):
                shop_name = o.get('shop', "")
                item = QTableWidgetItem(shop_name)
                if shop_name:
                    safe_shop = str(shop_name).strip().replace(" ", "-")
                    item.setData(Qt.UserRole, f"https://www.etsy.com/shop/{safe_shop}")
                self.shop_opps_table.setItem(i, 0, item)
                self.shop_opps_table.setItem(i, 1, QTableWidgetItem(str(o['catalog_size'])))
                self.shop_opps_table.setItem(i, 2, QTableWidgetItem(f"${o['avg_price']:.2f}"))
                self.shop_opps_table.setItem(i, 3, QTableWidgetItem(f"{o['avg_rating']:.2f}"))
                self.shop_opps_table.setItem(i, 4, QTableWidgetItem(str(int(o['reviews']))))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            sort_restore_start = time.time()
            self.shop_opps_table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.shop_opps_table.setUpdatesEnabled(True)
            self.shop_opps_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "ShopOppsTable", 
                len(shop_opps), 5, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.shop_opps_table.setUpdatesEnabled(True)
            self.shop_opps_table.blockSignals(False)
        self._check_all_loaded()

    def _check_all_loaded(self):
        if hasattr(self, 'current_top_opps') and hasattr(self, 'current_ing_opps') and hasattr(self, 'current_price_opps'):
            self._generate_summary(self.current_top_opps, self.current_ing_opps, self.current_price_opps)
            self.set_loading(False)
            
    def _generate_summary(self, top_opps, ing_opps, price_opps):
        if not top_opps:
            self.summary_text.setText("Insufficient data to generate opportunity summary.")
            return
            
        top = top_opps[0]
        best_ing = ing_opps[0]['name'] if ing_opps else "key ingredients"
        second_ing = ing_opps[1]['name'] if len(ing_opps) > 1 else "supporting materials"
        
        summary = f"There is a significant opportunity for premium products in the <b>{top['category']}</b> category. "
        summary += f"Targeting price points around <b>${top['avg_price']:.2f}</b> could yield high returns with relatively "
        
        if top['competition'] < 20:
            summary += "low competition."
        else:
            summary += "moderate competition but high demand."
            
        summary += f" Formulations including <b>{best_ing}</b> and <b>{second_ing}</b> are currently showing strong market indicators."
        
        if price_opps:
            best_price = max(price_opps, key=lambda x: x['rating'])
            summary += f" The <b>{best_price['range']}</b> price range shows the highest customer satisfaction (Avg {best_price['rating']:.2f} rating)."
            
        self.summary_text.setText(summary)
