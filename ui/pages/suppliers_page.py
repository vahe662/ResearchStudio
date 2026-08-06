import time

import requests
from bs4 import BeautifulSoup
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from models.supplier import Supplier
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import EnhancedTable, add_help_to_layout
from ui.workers.worker_manager import WorkerManager


class SuppliersPage(BasePage):
    def __init__(self, repository):
        super().__init__()
        self.repository = repository
        self.current_supplier = None
        
        layout = QVBoxLayout(self)
        add_help_to_layout(layout, "suppliers", "Suppliers")
        
        # Main Splitter: Left (List) | Right (Tabs: General, Rules, Tester, Health)
        self.splitter = QSplitter(Qt.Horizontal)
        
        # --- Left Panel: Supplier List ---
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        
        # Search and Refresh
        list_controls = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh")
        list_controls.addWidget(self.refresh_btn)
        left_layout.addLayout(list_controls)
        
        self.table = EnhancedTable(0, 3)
        self.table.setHorizontalHeaderLabels(["Name", "Category", "Enabled"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        left_layout.addWidget(self.table)
        
        # Add / Delete Buttons
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("Add Supplier")
        self.delete_btn = QPushButton("Delete")
        self.import_btn = QPushButton("Import")
        self.export_btn = QPushButton("Export")
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.delete_btn)
        btn_layout.addWidget(self.import_btn)
        btn_layout.addWidget(self.export_btn)
        left_layout.addLayout(btn_layout)
        
        self.splitter.addWidget(left_panel)
        
        # --- Right Panel: Tabs ---
        self.tabs = QTabWidget()
        
        # Tab 1: General Info
        self.general_tab = QWidget()
        self.setup_general_tab()
        self.tabs.addTab(self.general_tab, "General")
        
        # Tab 2: Extraction Rules
        self.rules_tab = QWidget()
        self.setup_rules_tab()
        self.tabs.addTab(self.rules_tab, "Extraction Rules")
        
        # Tab 3: Tester
        self.tester_tab = QWidget()
        self.setup_tester_tab()
        self.tabs.addTab(self.tester_tab, "Tester")
        
        # Tab 4: Health
        self.health_tab = QWidget()
        self.setup_health_tab()
        self.tabs.addTab(self.health_tab, "Health")
        
        self.splitter.addWidget(self.tabs)
        self.splitter.setSizes([400, 800])
        layout.addWidget(self.splitter)
        
        # Footer Action Buttons
        footer = QHBoxLayout()
        self.save_btn = QPushButton("Save Changes")
        self.save_btn.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold;")
        footer.addStretch()
        footer.addWidget(self.save_btn)
        layout.addLayout(footer)
        
        # Signals
        self.refresh_btn.clicked.connect(self.refresh)
        self.add_btn.clicked.connect(self.add_new_supplier)
        self.delete_btn.clicked.connect(self.delete_selected_supplier)
        self.import_btn.clicked.connect(self.import_suppliers)
        self.export_btn.clicked.connect(self.export_suppliers)
        self.save_btn.clicked.connect(self.save_supplier)
        self.table.itemSelectionChanged.connect(self.load_selected_supplier)
        self.worker_manager = WorkerManager.instance()
        # self.refresh() - removed to prevent double refresh on load

    def setup_general_tab(self):
        layout = QFormLayout(self.general_tab)
        self.name_edit = QLineEdit()
        self.website_edit = QLineEdit()
        self.country_edit = QLineEdit()
        self.currency_edit = QLineEdit()
        self.category_edit = QLineEdit()
        self.enabled_check = QCheckBox("Enabled")
        self.search_url_edit = QLineEdit()
        self.search_url_edit.setPlaceholderText("https://example.com/search?q={query}")
        self.product_url_edit = QLineEdit()
        self.notes_edit = QTextEdit()
        
        layout.addRow("Supplier Name:", self.name_edit)
        layout.addRow("Website:", self.website_edit)
        layout.addRow("Country:", self.country_edit)
        layout.addRow("Currency:", self.currency_edit)
        layout.addRow("Category:", self.category_edit)
        layout.addRow("", self.enabled_check)
        layout.addRow("Search URL Template:", self.search_url_edit)
        layout.addRow("Product URL Pattern:", self.product_url_edit)
        layout.addRow("Notes:", self.notes_edit)

    def setup_rules_tab(self):
        layout = QFormLayout(self.rules_tab)
        self.title_sel = QLineEdit()
        self.price_sel = QLineEdit()
        self.desc_sel = QLineEdit()
        self.img_sel = QLineEdit()
        self.sku_sel = QLineEdit()
        self.ing_sel = QLineEdit()
        self.mat_sel = QLineEdit()
        self.pag_sel = QLineEdit()
        self.next_sel = QLineEdit()
        
        layout.addRow("Title Selector:", self.title_sel)
        layout.addRow("Price Selector:", self.price_sel)
        layout.addRow("Description Selector:", self.desc_sel)
        layout.addRow("Image Selector:", self.img_sel)
        layout.addRow("SKU Selector:", self.sku_sel)
        layout.addRow("Ingredient Selector:", self.ing_sel)
        layout.addRow("Material Selector:", self.mat_sel)
        layout.addRow("Pagination Selector:", self.pag_sel)
        layout.addRow("Next Page Selector:", self.next_sel)

    def setup_tester_tab(self):
        layout = QVBoxLayout(self.tester_tab)
        
        controls = QHBoxLayout()
        self.test_query = QLineEdit()
        self.test_query.setPlaceholderText("Enter test keyword (e.g. Olive Oil)")
        self.test_btn = QPushButton("Run Test")
        controls.addWidget(self.test_query)
        controls.addWidget(self.test_btn)
        layout.addLayout(controls)
        
        self.test_results = QTextEdit()
        self.test_results.setReadOnly(True)
        layout.addWidget(QLabel("Test Output:"))
        layout.addWidget(self.test_results)
        
        self.test_btn.clicked.connect(self.run_supplier_test)

    def setup_health_tab(self):
        layout = QFormLayout(self.health_tab)
        self.health_status = QLabel("Unknown")
        self.health_last = QLabel("Never")
        self.health_response = QLabel("0 ms")
        self.health_products = QLabel("0")
        self.health_errors = QTextEdit()
        self.health_errors.setReadOnly(True)
        
        layout.addRow("Status:", self.health_status)
        layout.addRow("Last Test:", self.health_last)
        layout.addRow("Response Time:", self.health_response)
        layout.addRow("Products Found:", self.health_products)
        layout.addRow("Error Log:", self.health_errors)

    def refresh(self):
        super().refresh()
        self.worker_manager.submit(
            self.repository.get_all_suppliers, 
            name="suppliers_load", 
            owner=self,
            generation=self.generation,
            callback=self._on_suppliers_loaded
        )

    def _on_suppliers_loaded(self, suppliers):
        self.logger.info("Entering _on_suppliers_loaded")
        if not self.table: return
        try:
            self.table.blockSignals(True)
            self.table.setUpdatesEnabled(False)
            
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.table.setSortingEnabled(False)
            self.table.setRowCount(len(suppliers))
            for row, s in enumerate(suppliers):
                name_item = QTableWidgetItem(s["name"])
                name_item.setData(Qt.UserRole, s["id"])
                
                self.table.setItem(row, 0, name_item)
                self.table.setItem(row, 1, QTableWidgetItem(s["category"] or ""))
                enabled_text = "Yes" if s["enabled"] else "No"
                self.table.setItem(row, 2, QTableWidgetItem(enabled_text))
            
            header.setSectionResizeMode(0, QHeaderView.Stretch)
            header.setSectionResizeMode(1, QHeaderView.Interactive)
            header.setSectionResizeMode(2, QHeaderView.Interactive)
            
            self.table.setSortingEnabled(True)
        except Exception as e:
            self.logger.error("Error in _on_suppliers_loaded: %s", e)
        finally:
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
            self.logger.info("Finished _on_suppliers_loaded")

    def load_selected_supplier(self):
        row = self.table.currentRow()
        if row < 0: return
        
        supplier_id = self.table.item(row, 0).data(Qt.UserRole)
        self.worker_manager.submit(
            self.repository.get_supplier_by_id, 
            supplier_id, 
            name="supplier_detail",
            owner=self,
            generation=self.generation,
            callback=self._display_supplier
        )

    def _display_supplier(self, row_data):
        if not row_data: return
        self.current_supplier = Supplier.from_row(row_data)
        s = self.current_supplier
        
        self.name_edit.setText(s.name)
        self.website_edit.setText(s.website or "")
        self.country_edit.setText(s.country or "")
        self.currency_edit.setText(s.currency or "USD")
        self.category_edit.setText(s.category or "")
        self.enabled_check.setChecked(s.enabled)
        self.search_url_edit.setText(s.search_url_template or "")
        self.product_url_edit.setText(s.product_url_pattern or "")
        self.notes_edit.setText(s.notes or "")
        
        self.title_sel.setText(s.title_selector or "")
        self.price_sel.setText(s.price_selector or "")
        self.desc_sel.setText(s.description_selector or "")
        self.img_sel.setText(s.image_selector or "")
        self.sku_sel.setText(s.sku_selector or "")
        self.ing_sel.setText(s.ingredient_selector or "")
        self.mat_sel.setText(s.material_selector or "")
        self.pag_sel.setText(s.pagination_selector or "")
        self.next_sel.setText(s.next_page_selector or "")
        
        self.health_status.setText(s.status or "Unknown")
        self.health_last.setText(s.last_test or "Never")
        self.health_response.setText(f"{s.response_time or 0} ms")
        self.health_products.setText(str(s.products_found or 0))
        self.health_errors.setText(s.error_log or "")
        
        self.test_results.clear()

    def save_supplier(self):
        if not self.name_edit.text():
            QMessageBox.warning(self, "Validation Error", "Supplier name is required.")
            return
            
        data = {
            "name": self.name_edit.text(),
            "website": self.website_edit.text(),
            "country": self.country_edit.text(),
            "currency": self.currency_edit.text(),
            "category": self.category_edit.text(),
            "enabled": 1 if self.enabled_check.isChecked() else 0,
            "search_url_template": self.search_url_edit.text(),
            "product_url_pattern": self.product_url_edit.text(),
            "notes": self.notes_edit.toPlainText(),
            
            "title_selector": self.title_sel.text(),
            "price_selector": self.price_sel.text(),
            "description_selector": self.desc_sel.text(),
            "image_selector": self.img_sel.text(),
            "sku_selector": self.sku_sel.text(),
            "ingredient_selector": self.ing_sel.text(),
            "material_selector": self.mat_sel.text(),
            "pagination_selector": self.pag_sel.text(),
            "next_page_selector": self.next_sel.text(),
        }
        
        if self.current_supplier and self.current_supplier.id:
            self.repository.update_supplier(self.current_supplier.id, data)
        else:
            self.repository.add_supplier(data)
            
        QMessageBox.information(self, "Success", "Supplier saved successfully.")
        self.refresh()

    def add_new_supplier(self):
        self.current_supplier = None
        self.name_edit.clear()
        self.website_edit.clear()
        self.country_edit.clear()
        self.currency_edit.setText("USD")
        self.category_edit.clear()
        self.enabled_check.setChecked(True)
        self.search_url_edit.clear()
        self.product_url_edit.clear()
        self.notes_edit.clear()
        
        self.title_sel.clear()
        self.price_sel.clear()
        self.desc_sel.clear()
        self.img_sel.clear()
        self.sku_sel.clear()
        self.ing_sel.clear()
        self.mat_sel.clear()
        self.pag_sel.clear()
        self.next_sel.clear()
        
        self.tabs.setCurrentIndex(0)
        self.name_edit.setFocus()

    def delete_selected_supplier(self):
        row = self.table.currentRow()
        if row < 0: return
        
        supplier_id = self.table.item(row, 0).data(Qt.UserRole)
        name = self.table.item(row, 0).text()
        
        reply = QMessageBox.question(self, "Confirm Delete", f"Are you sure you want to delete '{name}'?",
                                     QMessageBox.Yes | QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            self.repository.delete_supplier(supplier_id)
            self.refresh()
            self.add_new_supplier()

    def import_suppliers(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, "Import Suppliers", "", "CSV Files (*.csv)")
        if not path: return
        
        try:
            with open(path, "r", encoding="utf-8") as f:
                csv_data = f.read()
            self.repository.import_suppliers(csv_data)
            QMessageBox.information(self, "Success", "Suppliers imported successfully.")
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self, "Import Error", str(e))

    def export_suppliers(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export Suppliers", "suppliers.csv", "CSV Files (*.csv)")
        if not path: return
        
        try:
            csv_data = self.repository.export_suppliers()
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(csv_data)
            QMessageBox.information(self, "Success", f"Suppliers exported to {path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def run_supplier_test(self):
        keyword = self.test_query.text()
        if not keyword:
            QMessageBox.warning(self, "Test Error", "Please enter a keyword to test.")
            return
            
        if not self.search_url_edit.text() or "{query}" not in self.search_url_edit.text():
            QMessageBox.warning(self, "Test Error", "A valid Search URL Template with {query} is required.")
            return
            
        if self.worker_manager.is_running("supplier_test"):
            return

        self.test_results.append(f"Testing keyword: {keyword}")
        
        # We'll use a worker to run the test in background to avoid freezing UI
        self.worker_manager.submit(
            self._perform_test, 
            keyword, 
            name="supplier_test", 
            callback=self._on_test_finished
        )
        self.test_btn.setEnabled(False)

    def _perform_test(self, keyword):
        results = []
        try:
            url = self.search_url_edit.text().replace("{query}", keyword)
            start_time = time.time()
            response = requests.get(url, timeout=10)
            response_time = int((time.time() - start_time) * 1000)
            
            results.append(f"✓ Search page downloaded ({response.status_code})")
            results.append(f"Response time: {response_time} ms")
            
            soup = BeautifulSoup(response.text, "html.parser")
            
            # Simple heuristic for products found if selector not provided: count links
            # But we should use the provided selectors
            
            # Check selectors
            selectors = {
                "Title": self.title_sel.text(),
                "Price": self.price_sel.text(),
                "Image": self.img_sel.text(),
            }
            
            found_count = 0
            # If we have a title selector, let's try to find elements
            if selectors["Title"]:
                elements = soup.select(selectors["Title"])
                found_count = len(elements)
                if found_count > 0:
                    results.append(f"✓ Products found: {found_count}")
                    first_title = elements[0].get_text(strip=True)
                    results.append(f"✓ Title extracted: {first_title[:50]}...")
                    
                    # Test URL extraction
                    link = elements[0].find_parent("a") or elements[0].find("a")
                    if link and link.get("href"):
                        results.append(f"✓ Product URL extracted: {link.get('href')[:50]}...")
                    else:
                        results.append("✗ Failed: Product URL not found in/near title.")
                else:
                    results.append(f"✗ Failed: No products found with selector '{selectors['Title']}'")
            else:
                results.append("! Warning: No Title Selector provided.")

            if selectors["Price"]:
                price_elements = soup.select(selectors["Price"])
                if price_elements:
                    results.append(f"✓ Price extracted: {price_elements[0].get_text(strip=True)}")
                else:
                    results.append(f"✗ Failed: Price selector '{selectors['Price']}' returned no data.")

            if selectors["Image"]:
                img_elements = soup.select(selectors["Image"])
                if img_elements:
                    img_url = img_elements[0].get("src") or img_elements[0].get("data-src") or "Unknown"
                    results.append(f"✓ Image extracted: {img_url[:50]}...")
                else:
                    results.append(f"✗ Failed: Image selector '{selectors['Image']}' returned no data.")
                    
            # Update health in DB
            health_data = {
                "status": "Healthy" if found_count > 0 else "Failing",
                "last_test": time.strftime("%Y-%m-%d %H:%M:%S"),
                "response_time": response_time,
                "products_found": found_count,
                "error_log": "\n".join(results)
            }
            if self.current_supplier and self.current_supplier.id:
                self.repository.update_supplier(self.current_supplier.id, health_data)

            return "\n".join(results)
            
        except Exception as e:
            return f"✗ Test Failed: {e!s}"

    def _on_test_finished(self, output):
        self.test_results.append(output)
        self.test_btn.setEnabled(True)
        # Refresh current view if possible
        if self.current_supplier:
            self.load_selected_supplier()
