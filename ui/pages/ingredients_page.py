from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QPushButton, QSplitter, QTableWidgetItem,
    QVBoxLayout, QWidget,
)
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import EnhancedTable, TableFilterWidget, add_help_to_layout
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation

class IngredientsPage(BasePage):
    def __init__(self, repository):
        super().__init__()
        self.repository = repository

        layout = QVBoxLayout(self)
        add_help_to_layout(layout, "ingredients", "Ingredients")

        splitter = QSplitter(Qt.Horizontal)
        self.table = EnhancedTable(0, 6)
        self.table.setHorizontalHeaderLabels([
            "Ingredient", "INCI Name", "Common Name", "Category", "Aliases", "Supplier Products",
        ])
        self._configure_table(self.table, stretch_column=0)
        splitter.addWidget(self.table)

        controls = QHBoxLayout()
        self.filter_widget = TableFilterWidget(self.table)
        self.category_box = QComboBox()
        self.category_box.addItem("All categories", None)
        self.refresh_button = QPushButton("Refresh")
        
        controls.addWidget(self.filter_widget)
        controls.addWidget(self.category_box)
        controls.addWidget(self.refresh_button)
        layout.addLayout(controls)

        unknown_panel = QWidget()
        unknown_layout = QVBoxLayout(unknown_panel)
        unknown_layout.addWidget(QLabel("Pending Ingredient Candidates"))
        self.unknown_table = EnhancedTable(0, 2)
        self.unknown_table.setHorizontalHeaderLabels(["Candidate", "Times Seen"])
        self._configure_table(self.unknown_table, stretch_column=0)
        unknown_layout.addWidget(self.unknown_table)
        unknown_actions = QHBoxLayout()
        self.resolve_button = QPushButton("Mark Resolved")
        self.ignore_button = QPushButton("Ignore")
        unknown_actions.addWidget(self.resolve_button)
        unknown_actions.addWidget(self.ignore_button)
        unknown_layout.addLayout(unknown_actions)
        splitter.addWidget(unknown_panel)
        splitter.setSizes([800, 350])
        layout.addWidget(splitter)

        self.status = QLabel("Ready")
        layout.addWidget(self.status)
        self.intelligence = QLabel("Select an ingredient for listing, shop, price, and rating intelligence.")
        layout.addWidget(self.intelligence)
        self.category_box.currentIndexChanged.connect(self.refresh_ingredients)
        self.refresh_button.clicked.connect(self.refresh)
        self.resolve_button.clicked.connect(lambda: self._set_unknown_status("resolved"))
        self.ignore_button.clicked.connect(lambda: self._set_unknown_status("ignored"))
        self.table.itemSelectionChanged.connect(self.show_intelligence)
        # self.refresh() - removed to prevent double refresh on load

    @staticmethod
    def _configure_table(table, stretch_column):
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        header = table.horizontalHeader()
        header.setSectionResizeMode(stretch_column, QHeaderView.Stretch)
        for column in range(table.columnCount()):
            if column != stretch_column:
                header.setSectionResizeMode(column, QHeaderView.Interactive)
                table.setColumnWidth(column, 100)

    def refresh_categories(self):
        current_id = self.category_box.currentData()
        self.category_box.blockSignals(True)
        self.category_box.clear()
        self.category_box.addItem("Loading categories...", None)
        
        self.worker_manager.submit(
            self.repository.get_categories,
            name="ing_categories",
            owner=self,
            generation=self.generation,
            callback=lambda cats: self._on_categories_loaded(cats, current_id)
        )

    def _on_categories_loaded(self, cats, current_id):
        self.category_box.clear()
        self.category_box.addItem("All categories", None)
        for category_id, name in cats:
            self.category_box.addItem(name, category_id)
        index = self.category_box.findData(current_id)
        self.category_box.setCurrentIndex(index if index >= 0 else 0)
        self.category_box.blockSignals(False)
        
        # Sequentially refresh ingredients after categories are ready
        QTimer.singleShot(0, self.refresh_ingredients)

    def refresh(self):
        super().refresh()
        self.refresh_categories()
        # self.refresh_ingredients()  # Now triggered by _on_categories_loaded
        self.refresh_unknowns()

    @Instrumentation.trace
    def refresh_ingredients(self):
        self.status.setText("Loading ingredients...")
        # Note: Search is handled by filter_widget now, so we pass empty search
        self.worker_manager.submit(
            self.repository.get_all, 
            "", self.category_box.currentData(),
            name="ing_load",
            owner=self,
            generation=self.generation,
            callback=self._on_ingredients_loaded
        )

    @Instrumentation.trace
    def _on_ingredients_loaded(self, ingredients):
        self.logger.info("Entering _on_ingredients_loaded")
        if not self.table:
            self.logger.warning("Table is invalid, skipping")
            return
            
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "IngredientsTable")
            self.table.blockSignals(True)
            self.table.setUpdatesEnabled(False)
            
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.table.setRowCount(len(ingredients))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for row_index, row in enumerate(ingredients):
                values = [row[1], row[2] or "", row[3] or "", row[5], str(row[6]), str(row[7])]
                for column, value in enumerate(values):
                    self.table.setItem(row_index, column, QTableWidgetItem(value))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(0, QHeaderView.Stretch)
            for column in range(1, 6):
                header.setSectionResizeMode(column, QHeaderView.Interactive)
            
            sort_restore_start = time.time()
            self.table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "IngredientsTable", 
                len(ingredients), 6, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
            
            self.status.setText(f"{len(ingredients)} ingredients shown")
            self.logger.info("Finished _on_ingredients_loaded")
        finally:
            Instrumentation.mark_ui_update_end()
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)

    def refresh_unknowns(self):
        self.worker_manager.submit(
            self.repository.get_unknowns,
            name="ing_unknowns",
            owner=self,
            generation=self.generation,
            callback=self._on_unknowns_loaded
        )

    @Instrumentation.trace
    def _on_unknowns_loaded(self, unknowns):
        try:
            self.unknown_table.blockSignals(True)
            self.unknown_table.setUpdatesEnabled(False)
            
            header = self.unknown_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.unknown_table.setSortingEnabled(False)
            self.unknown_table.setRowCount(len(unknowns))
            for row_index, row in enumerate(unknowns):
                name_item = QTableWidgetItem(row[1])
                name_item.setData(Qt.UserRole, row[0])
                self.unknown_table.setItem(row_index, 0, name_item)
                self.unknown_table.setItem(row_index, 1, QTableWidgetItem(str(row[2])))
            
            header.setSectionResizeMode(0, QHeaderView.Stretch)
            header.setSectionResizeMode(1, QHeaderView.Interactive)
            
            self.unknown_table.setSortingEnabled(True)
        except Exception as e:
            self.logger.error(f"Error in _on_unknowns_loaded: {e}")
        finally:
            self.unknown_table.setUpdatesEnabled(True)
            self.unknown_table.blockSignals(False)

    def _set_unknown_status(self, status):
        row = self.unknown_table.currentRow()
        item = self.unknown_table.item(row, 0) if row >= 0 else None
        if item is None:
            return
        self.repository.update_unknown_status(item.data(Qt.UserRole), status)
        self.refresh_unknowns()

    @Instrumentation.trace
    def show_intelligence(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None:
            return
        
        self.worker_manager.submit(
            self.repository.get_intelligence, 
            item.text(),
            name="ing_intel",
            owner=self,
            generation=self.generation,
            callback=lambda data: self._on_intel_loaded(data, item.text())
        )

    @Instrumentation.trace
    def _on_intel_loaded(self, data, ingredient_name):
        price = f"${data['average_price']:.2f}" if data['average_price'] is not None else "—"
        rating = f"{data['average_rating']:.2f}" if data['average_rating'] is not None else "—"
        partners = ", ".join(name for name, _ in data["partners"]) or "—"
        keywords = ", ".join(name for name, _ in data["keywords"]) or "—"
        self.intelligence.setText(
            f"Listings using {ingredient_name}: {data['listings']} | Shops: {data['shops']} | Average price: {price} | Average rating: {rating}\n"
            f"Common partner ingredients: {partners}\nKeyword trends: {keywords}"
        )
