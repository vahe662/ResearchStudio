from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QScrollArea,
    QSplitter,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.instrumentation import Instrumentation
from ui.utils import open_etsy_url
from ui.widgets.base_widgets import EnhancedTable, StandardDock, TableFilterWidget
from ui.workers.worker_manager import WorkerManager


class IngredientExplorerDock(StandardDock):
    def __init__(self, repository, parent=None):
        super().__init__("Ingredient Explorer", parent, help_key="ingredient_explorer")
        self.repository = repository
        self.worker_manager = WorkerManager.instance()
        self.setObjectName("ingredientExplorerDock")
        self.setMinimumWidth(800)
        
        # Horizontal Splitter for Left/Right panels
        self.h_splitter = QSplitter(Qt.Horizontal)
        
        # LEFT PANEL
        self.left_panel = QWidget()
        self.left_layout = QVBoxLayout(self.left_panel)
        self.left_layout.setContentsMargins(0, 0, 0, 0)
        
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search ingredients...")
        self.search_box.textChanged.connect(self.filter_list)
        self.left_layout.addWidget(self.search_box)
        
        self.ingredient_list = QListWidget()
        self.ingredient_list.itemSelectionChanged.connect(self.on_ingredient_selected)
        self.left_layout.addWidget(self.ingredient_list)
        
        # RIGHT PANEL
        self.right_scroll = QScrollArea()
        self.right_scroll.setWidgetResizable(True)
        self.right_content = QWidget()
        self.right_layout = QVBoxLayout(self.right_content)
        
        # General Info
        self.general_group = self._create_section("GENERAL", color="#e67e22")
        self.gen_labels = {}
        self._add_gen_stat("Ingredient name", "name")
        self._add_gen_stat("Total products", "total_products")
        self._add_gen_stat("Percentage of database", "percentage")
        self._add_gen_stat("Average product price", "avg_price")
        self._add_gen_stat("Average rating", "avg_rating")
        self._add_gen_stat("Average reviews", "avg_reviews")
        self.right_layout.addWidget(self.general_group)
        
        # Summary
        self.summary_group = self._create_section("SUMMARY", color="#e67e22")
        self.summary_text = QLabel()
        self.summary_text.setWordWrap(True)
        self.summary_text.setStyleSheet("font-style: italic; color: #555;")
        self.summary_group.layout().addWidget(self.summary_text)
        self.right_layout.addWidget(self.summary_group)
        
        # Common Pairings
        self.pairings_group = self._create_section("COMMON PAIRINGS", color="#e67e22")
        self.pairings_table = EnhancedTable(0, 3)
        self.pairings_table.setHorizontalHeaderLabels(["Ingredient", "Count", "%"])
        self.pairings_table.setFixedHeight(200)
        self.pairings_group.layout().addWidget(TableFilterWidget(self.pairings_table))
        self.pairings_group.layout().addWidget(self.pairings_table)
        self.right_layout.addWidget(self.pairings_group)
        
        # Top Shops
        self.shops_group = self._create_section("TOP SHOPS", color="#e67e22")
        self.shops_table = EnhancedTable(0, 3)
        self.shops_table.setHorizontalHeaderLabels(["Shop", "Products", "Avg Rating"])
        self.shops_table.setFixedHeight(200)
        self.shops_table.itemDoubleClicked.connect(self.on_shop_double_clicked)
        self.shops_group.layout().addWidget(TableFilterWidget(self.shops_table))
        self.shops_group.layout().addWidget(self.shops_table)
        self.right_layout.addWidget(self.shops_group)
        
        # Products
        self.products_group = self._create_section("PRODUCTS", color="#e67e22")
        self.products_table = EnhancedTable(0, 5)
        self.products_table.setHorizontalHeaderLabels(["Product", "Shop", "Price", "Rating", "Reviews"])
        self.products_table.setFixedHeight(300)
        self.products_table.itemDoubleClicked.connect(self.on_product_double_clicked)
        self.products_group.layout().addWidget(TableFilterWidget(self.products_table))
        self.products_group.layout().addWidget(self.products_table)
        self.right_layout.addWidget(self.products_group)
        
        self.right_layout.addStretch()
        self.right_scroll.setWidget(self.right_content)
        self.h_splitter.addWidget(self.right_scroll)
        
        self.h_splitter.setSizes([250, 550])
        self.main_layout.addWidget(self.h_splitter)
        
        self.all_ingredients = []
        
    def _add_gen_stat(self, label_text, key):
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 2, 0, 2)
        lbl = QLabel(label_text)
        val = QLabel("—")
        val.setAlignment(Qt.AlignRight)
        row_layout.addWidget(lbl)
        row_layout.addWidget(val)
        self.general_group.layout().addWidget(row)
        self.gen_labels[key] = val
        
    def refresh(self):
        super().refresh()
        if not self._active:
            return
        self.set_loading(True)
        self.worker_manager.submit(
            self.repository.get_ingredient_explorer_list,
            name="ing_explorer_list",
            owner=self,
            generation=self.generation,
            callback=self._on_list_loaded
        )

    def _on_list_loaded(self, ingredients):
        self.all_ingredients = ingredients
        self.filter_list()
        self.set_loading(False)
            
    def filter_list(self):
        search_text = self.search_box.text().lower()
        self.ingredient_list.clear()
        for ing in self.all_ingredients:
            name = ing.get("name") or ing.get("ingredient_name", "")
            count = ing.get("count") or ing.get("product_count", 0)
            if search_text in name.lower():
                self.ingredient_list.addItem(f"{name} ({count})")
                
    def on_ingredient_selected(self):
        selected = self.ingredient_list.currentItem()
        if not selected:
            return
            
        # Extract name from "Name (Count)"
        text = selected.text()
        ingredient_name = text.rsplit(" (", 1)[0]
        
        self.set_loading(True)
        
        self.worker_manager.submit(
            self.repository.get_ingredient_details, ingredient_name,
            name="ing_explorer_detail",
            owner=self,
            generation=self.generation,
            callback=self._on_details_loaded
        )
        
        self.worker_manager.submit(
            self.repository.get_ingredient_pairings, ingredient_name,
            name="ing_explorer_pairings",
            owner=self,
            generation=self.generation,
            callback=self._on_pairings_loaded
        )
        
        self.worker_manager.submit(
            self.repository.get_ingredient_shops, ingredient_name,
            name="ing_explorer_shops",
            owner=self,
            generation=self.generation,
            callback=self._on_shops_loaded
        )
        
        self.worker_manager.submit(
            self.repository.get_ingredient_products, ingredient_name,
            name="ing_explorer_products",
            owner=self,
            generation=self.generation,
            callback=self._on_products_loaded
        )

    def _on_details_loaded(self, details):
        name = details.get("name", "")
        self.gen_labels["name"].setText(f"<b>{name}</b>")
        self.gen_labels["total_products"].setText(str(details.get("count") or details.get("total_products", 0)))
        
        perc = details.get("percentage") or details.get("percentage_of_db", 0)
        self.gen_labels["percentage"].setText(f"{perc:.2f}%")
        
        self.gen_labels["avg_price"].setText(f"${details.get('avg_price') or 0:.2f}")
        self.gen_labels["avg_rating"].setText(f"{details.get('avg_rating') or 0:.2f}")
        self.gen_labels["avg_reviews"].setText(f"{details.get('avg_reviews') or 0:.1f}")
        self.set_loading(False)

    @Instrumentation.trace
    def _on_pairings_loaded(self, pairings):
        if not self.pairings_table: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "PairingsTable")
            self.pairings_table.blockSignals(True)
            self.pairings_table.setUpdatesEnabled(False)
            
            header = self.pairings_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.pairings_table.setSortingEnabled(False)
            
            row_count_start = time.time()
            self.pairings_table.setRowCount(len(pairings))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            pairing_names = []
            for i, p in enumerate(pairings):
                pname = p.get("name") or p.get("partner", "")
                self.pairings_table.setItem(i, 0, QTableWidgetItem(pname))
                self.pairings_table.setItem(i, 1, QTableWidgetItem(str(p["count"])))
                self.pairings_table.setItem(i, 2, QTableWidgetItem(f"{p['percentage']:.1f}%"))
                if i < 3:
                    pairing_names.append(pname)
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            self.pairings_table.setSortingEnabled(True)
            self.pairings_table.setUpdatesEnabled(True)
            self.pairings_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "PairingsTable", 
                len(pairings), 3, 
                row_count_duration, 
                set_item_duration, 
                0, 
                total_duration
            )
            
            self._update_summary(pairing_names)
        finally:
            Instrumentation.mark_ui_update_end()
            self.pairings_table.setUpdatesEnabled(True)
            self.pairings_table.blockSignals(False)

    @Instrumentation.trace
    def _on_shops_loaded(self, shops):
        if not self.shops_table: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "TopShopsTable")
            self.shops_table.blockSignals(True)
            self.shops_table.setUpdatesEnabled(False)
            
            header = self.shops_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.shops_table.setSortingEnabled(False)
            
            row_count_start = time.time()
            self.shops_table.setRowCount(len(shops))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, s in enumerate(shops):
                shop_name = s.get("shop", "")
                item = QTableWidgetItem(shop_name)
                if shop_name:
                    safe_shop = str(shop_name).strip().replace(" ", "-")
                    item.setData(Qt.UserRole, f"https://www.etsy.com/shop/{safe_shop}")
                self.shops_table.setItem(i, 0, item)
                self.shops_table.setItem(i, 1, QTableWidgetItem(str(s.get("count") or s.get("product_count", 0))))
                self.shops_table.setItem(i, 2, QTableWidgetItem(f"{s.get('rating') or s.get('avg_rating') or 0:.2f}"))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            self.shops_table.setSortingEnabled(True)
            self.shops_table.setUpdatesEnabled(True)
            self.shops_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "TopShopsTable", 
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

    @Instrumentation.trace
    def _on_products_loaded(self, products):
        if not self.products_table: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "ProductsTable")
            self.products_table.blockSignals(True)
            self.products_table.setUpdatesEnabled(False)
            
            header = self.products_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.products_table.setSortingEnabled(False)
            
            row_count_start = time.time()
            self.products_table.setRowCount(len(products))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, pr in enumerate(products):
                title_item = QTableWidgetItem(pr["title"])
                url = pr.get("url") or pr.get("listing_url", "")
                title_item.setData(Qt.UserRole, url)
                self.products_table.setItem(i, 0, title_item)
                self.products_table.setItem(i, 1, QTableWidgetItem(pr["shop"]))
                self.products_table.setItem(i, 2, QTableWidgetItem(f"${pr.get('price') or 0:.2f}"))
                self.products_table.setItem(i, 3, QTableWidgetItem(f"{pr.get('rating') or 0:.2f}"))
                self.products_table.setItem(i, 4, QTableWidgetItem(str(int(pr.get('reviews') or pr.get('review_count') or 0))))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            self.products_table.setSortingEnabled(True)
            self.products_table.setUpdatesEnabled(True)
            self.products_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "ProductsTable", 
                len(products), 5, 
                row_count_duration, 
                set_item_duration, 
                0, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.products_table.setUpdatesEnabled(True)
            self.products_table.blockSignals(False)

    def _update_summary(self, pairing_names):
        ingredient_name = self.gen_labels["name"].text().replace("<b>", "").replace("</b>", "")
        count = self.gen_labels["total_products"].text()
        perc = self.gen_labels["percentage"].text()
        price = self.gen_labels["avg_price"].text()
        
        pair_text = "no common pairings"
        if pairing_names:
            if len(pairing_names) > 1:
                pair_text = f"{', '.join(pairing_names[:-1])}, and {pairing_names[-1]}"
            else:
                pair_text = pairing_names[0]
                    
        summary = (
            f"{ingredient_name} appears in {count} products ({perc}). "
            f"It most commonly appears with {pair_text}. "
            f"Products containing {ingredient_name} have an average price of {price}."
        )
        self.summary_text.setText(summary)

    def on_product_double_clicked(self, item):
        row = item.row()
        url_item = self.products_table.item(row, 0)
        url = url_item.data(Qt.UserRole)
        if url:
            open_etsy_url(url=url)
            
    def on_shop_double_clicked(self, item):
        url = item.data(Qt.UserRole)
        if url:
            open_etsy_url(url=url)
            
        shop_name = self.shops_table.item(item.row(), 0).text()
        for i in range(self.products_table.rowCount()):
            row_shop = self.products_table.item(i, 1).text()
            self.products_table.setRowHidden(i, row_shop != shop_name)
