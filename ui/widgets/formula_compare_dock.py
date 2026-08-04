import json
import csv
from ui.utils import open_etsy_url
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QVBoxLayout, QWidget, QLabel, QLineEdit, QListWidget,
    QSplitter, QScrollArea, QFrame, QTableWidgetItem,
    QHeaderView, QHBoxLayout, QTextEdit, QPushButton, QFileDialog,
    QComboBox, QFormLayout, QGroupBox
)
from ui.widgets.base_widgets import StandardDock, EnhancedTable, TableFilterWidget
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation

class FormulaCompareDock(StandardDock):
    def __init__(self, repository, extractor, parent=None):
        super().__init__("Formula Compare", parent, help_key="formula_compare")
        self.repository = repository
        self.extractor = extractor
        self.worker_manager = WorkerManager.instance()
        self.setObjectName("formulaCompareDock")
        self.setMinimumWidth(900)
        self.current_results = []
        self.current_formula = []
        
        self.splitter = QSplitter(Qt.Vertical)
        
        # TOP: INPUT SECTION
        self.input_panel = QGroupBox("Input Formula")
        self.input_layout = QVBoxLayout(self.input_panel)
        
        self.input_type = QComboBox()
        self.input_type.addItems(["Ingredient List", "INCI List", "CSV Import", "Manual Entry"])
        self.input_layout.addWidget(QLabel("Input Method:"))
        self.input_layout.addWidget(self.input_type)
        
        self.input_text = QTextEdit()
        self.input_text.setPlaceholderText("Enter ingredients separated by commas or new lines...")
        self.input_layout.addWidget(self.input_text)
        
        self.btn_row = QHBoxLayout()
        self.btn_import = QPushButton("Import CSV")
        self.btn_import.clicked.connect(self.import_csv)
        self.btn_compare = QPushButton("Compare Formula")
        self.btn_compare.setStyleSheet("background-color: #27ae60; color: white; font-weight: bold;")
        self.btn_compare.clicked.connect(self.on_compare)
        
        self.btn_row.addWidget(self.btn_import)
        self.btn_row.addStretch()
        self.btn_row.addWidget(self.btn_compare)
        self.input_layout.addLayout(self.btn_row)
        
        self.splitter.addWidget(self.input_panel)
        
        # BOTTOM: RESULTS & ANALYSIS
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_content = QWidget()
        self.results_layout = QVBoxLayout(self.results_content)
        
        # Matching Results
        self.matching_group = self._create_section("MATCHING PRODUCTS", color="#2980b9")
        self.matching_table = EnhancedTable(0, 7)
        self.matching_table.setHorizontalHeaderLabels([
            "Similarity %", "Match Score", "Product Name", "Shop", "Price", "Rating", "Reviews"
        ])
        self.matching_table.setFixedHeight(250)
        self.matching_table.itemDoubleClicked.connect(self.on_product_double_clicked)
        self.matching_group.layout().addWidget(TableFilterWidget(self.matching_table))
        self.matching_group.layout().addWidget(self.matching_table)
        self.results_layout.addWidget(self.matching_group)
        
        # Analysis Panels (Horizontal Split)
        self.analysis_row = QHBoxLayout()
        
        # Ingredients Analysis
        self.ing_analysis_group = self._create_section("INGREDIENT ANALYSIS", color="#2980b9")
        self.ing_analysis_layout = QFormLayout()
        self.lbl_common = QLabel("—")
        self.lbl_missing = QLabel("—")
        self.lbl_unique = QLabel("—")
        self.lbl_pairings = QLabel("—")
        self.ing_analysis_layout.addRow("Common Ingredients:", self.lbl_common)
        self.ing_analysis_layout.addRow("Missing Ingredients:", self.lbl_missing)
        self.ing_analysis_layout.addRow("Unique Ingredients:", self.lbl_unique)
        self.ing_analysis_layout.addRow("Common Pairings Not Included:", self.lbl_pairings)
        self.ing_analysis_group.layout().addLayout(self.ing_analysis_layout)
        self.analysis_row.addWidget(self.ing_analysis_group)
        
        # Categorized Ingredients
        self.cat_group = self._create_section("TOP INGREDIENTS BY CATEGORY", color="#2980b9")
        self.cat_layout = QFormLayout()
        self.lbl_surfactants = QLabel("—")
        self.lbl_conditioners = QLabel("—")
        self.lbl_oils = QLabel("—")
        self.lbl_butters = QLabel("—")
        self.cat_layout.addRow("Top Surfactants:", self.lbl_surfactants)
        self.cat_layout.addRow("Top Conditioning Agents:", self.lbl_conditioners)
        self.cat_layout.addRow("Top Oils:", self.lbl_oils)
        self.cat_layout.addRow("Top Butters:", self.lbl_butters)
        self.cat_group.layout().addLayout(self.cat_layout)
        self.analysis_row.addWidget(self.cat_group)
        
        self.results_layout.addLayout(self.analysis_row)
        
        # Market Analysis
        self.market_group = self._create_section("MARKET ANALYSIS", color="#2980b9")
        self.market_layout = QFormLayout()
        self.lbl_segments = QLabel("—")
        self.lbl_est_price = QLabel("—")
        self.lbl_competition = QLabel("—")
        self.lbl_avg_rating = QLabel("—")
        self.lbl_avg_reviews = QLabel("—")
        self.lbl_confidence = QLabel("—")
        self.lbl_analyzed = QLabel("—")
        
        self.market_layout.addRow("Price Segments:", self.lbl_segments)
        self.market_layout.addRow("Est. Selling Price:", self.lbl_est_price)
        self.market_layout.addRow("Est. Competition:", self.lbl_competition)
        self.market_layout.addRow("Avg Rating:", self.lbl_avg_rating)
        self.market_layout.addRow("Avg Reviews:", self.lbl_avg_reviews)
        self.market_layout.addRow("Confidence Score:", self.lbl_confidence)
        self.market_layout.addRow("Products Analyzed:", self.lbl_analyzed)
        
        self.market_group.layout().addLayout(self.market_layout)
        self.results_layout.addWidget(self.market_group)
        
        # Insights
        self.insights_group = self._create_section("INSIGHTS", color="#2980b9")
        self.insights_text = QLabel("Run comparison to see insights.")
        self.insights_text.setWordWrap(True)
        self.insights_text.setStyleSheet("font-style: italic; color: #34495e; padding: 10px; background: #ecf0f1; border-radius: 5px;")
        self.insights_group.layout().addWidget(self.insights_text)
        self.results_layout.addWidget(self.insights_group)
        
        # Export Actions
        self.export_row = QHBoxLayout()
        self.btn_pdf = QPushButton("Export PDF")
        self.btn_pdf.clicked.connect(self.export_pdf)
        self.btn_csv = QPushButton("Export CSV")
        self.btn_csv.clicked.connect(self.export_csv)
        self.btn_history = QPushButton("Save to History")
        self.btn_history.clicked.connect(self.save_history)
        
        self.export_row.addWidget(self.btn_pdf)
        self.export_row.addWidget(self.btn_csv)
        self.export_row.addStretch()
        self.export_row.addWidget(self.btn_history)
        self.results_layout.addLayout(self.export_row)
        
        self.results_scroll.setWidget(self.results_content)
        self.splitter.addWidget(self.results_scroll)
        
        self.main_layout.addWidget(self.splitter)
        
        self.current_results = []

    @Instrumentation.trace
    def refresh(self):
        super().refresh()
        if not self._active:
            return
        # Formula compare doesn't need to refresh its input automatically
        
    def import_csv(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open CSV", "", "CSV Files (*.csv)")
        if file_path:
            try:
                with open(file_path, newline='', encoding='utf-8') as f:
                    reader = csv.reader(f)
                    ingredients = []
                    for row in reader:
                        ingredients.extend(row)
                    self.input_text.setText(", ".join(ingredients))
            except Exception as e:
                print(f"Error importing CSV: {e}")

    def on_compare(self):
        text = self.input_text.toPlainText()
        if not text:
            return
            
        self.generation += 1
        self.set_loading(True)
        try:
            # Normalize ingredients
            normalized = self.extractor.extract(text)
            if not normalized:
                normalized = [i.strip() for i in text.replace("\n", ",").split(",") if i.strip()]
            self.current_formula = normalized
                
            # Use Worker for heavy lifting
            self.worker_manager.submit(
                self.repository.find_similar_products, 
                normalized,
                name="formula_compare",
                owner=self,
                generation=self.generation,
                callback=self._on_compare_results,
                error_callback=lambda e: self.set_loading(False)
            )
        except Exception as e:
            print(f"Error starting comparison: {e}")
            self.set_loading(False)

    def _on_compare_results(self, results):
        self.current_results = results
        self.update_matching_table(results)
        
        if results:
            matched_ids = [r['listing_id'] for r in results]
            
            self.worker_manager.submit(
                self.repository.get_formula_analysis, 
                self.current_formula, matched_ids,
                name="formula_analysis",
                owner=self,
                generation=self.generation,
                callback=self.update_analysis_ui
            )
            
            self.worker_manager.submit(
                self.repository.get_formula_market_analysis, 
                matched_ids,
                name="formula_market",
                owner=self,
                generation=self.generation,
                callback=self.update_market_ui
            )
        else:
            self.set_loading(False)

    @Instrumentation.trace
    def update_matching_table(self, results):
        if not self.matching_table: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "MatchingProductsTable")
            self.matching_table.blockSignals(True)
            self.matching_table.setUpdatesEnabled(False)
            
            header = self.matching_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.matching_table.setSortingEnabled(False)
            
            row_count_start = time.time()
            self.matching_table.setRowCount(len(results))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for i, r in enumerate(results):
                self.matching_table.setItem(i, 0, QTableWidgetItem(f"{r['similarity']:.1f}%"))
                self.matching_table.setItem(i, 1, QTableWidgetItem(str(r['score'])))
                
                title_item = QTableWidgetItem(r.get('title', 'Unknown'))
                url = r.get('url') or r.get('listing_url', "")
                title_item.setData(Qt.UserRole, url)
                self.matching_table.setItem(i, 2, title_item)
                
                shop_name = r.get('shop', "")
                shop_item = QTableWidgetItem(shop_name)
                if shop_name:
                    safe_shop = str(shop_name).strip().replace(" ", "-")
                    shop_item.setData(Qt.UserRole, f"https://www.etsy.com/shop/{safe_shop}")
                self.matching_table.setItem(i, 3, shop_item)
                
                self.matching_table.setItem(i, 4, QTableWidgetItem(f"${r.get('price') or 0:.2f}"))
                self.matching_table.setItem(i, 5, QTableWidgetItem(f"{r.get('rating') or 0:.2f}"))
                self.matching_table.setItem(i, 6, QTableWidgetItem(str(int(r.get('reviews') or r.get('review_count') or 0))))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(QHeaderView.Stretch)
            
            self.matching_table.setSortingEnabled(True)
            self.matching_table.setUpdatesEnabled(True)
            self.matching_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "MatchingProductsTable", 
                len(results), 7, 
                row_count_duration, 
                set_item_duration, 
                0, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.matching_table.setUpdatesEnabled(True)
            self.matching_table.blockSignals(False)

    def update_analysis_ui(self, analysis):
        if not analysis: return
        self.lbl_common.setText(", ".join(analysis.get('common', [])[:10]))
        self.lbl_missing.setText(", ".join(analysis.get('missing', [])[:10]))
        self.lbl_unique.setText(", ".join(analysis.get('unique', [])[:10]))
        self.lbl_pairings.setText(", ".join(analysis.get('suggested_pairings', [])[:10]))
        
        self.lbl_surfactants.setText(", ".join(analysis.get('top_surfactants', [])[:5]))
        self.lbl_conditioners.setText(", ".join(analysis.get('top_conditioners', [])[:5]))
        self.lbl_oils.setText(", ".join(analysis.get('top_oils', [])[:5]))
        self.lbl_butters.setText(", ".join(analysis.get('top_butters', [])[:5]))
        self.set_loading(False)

    def update_market_ui(self, market):
        if not market: return
        segments = f"Budget: {market['budget']} | Mid: {market['mid']} | Premium: {market['premium']} | Luxury: {market['luxury']}"
        self.lbl_segments.setText(segments)
        self.lbl_est_price.setText(f"${market.get('est_price') or 0:.2f}")
        self.lbl_competition.setText(str(market.get('competition', 'Unknown')))
        self.lbl_avg_rating.setText(f"{market.get('avg_rating') or 0:.2f}")
        self.lbl_avg_reviews.setText(f"{market.get('avg_reviews') or 0:.0f}")
        self.lbl_confidence.setText(f"{market.get('confidence') or 0:.1f}%")
        self.lbl_analyzed.setText(str(market.get('count', 0)))
        
        # Generate insights once we have both
        if hasattr(self, 'current_formula') and self.current_results:
            # Re-fetch analysis from worker if needed or just use current labels
            self.generate_insights(self.current_formula, self.current_results, {}, market)

    def generate_insights(self, formula, results, analysis, market):
        if not results:
            self.insights_text.setText("No similar products found in the database.")
            return
            
        best_match = results[0]
        summary = (
            f"This formula shares {best_match['similarity']:.1f}% similarity with {market['count']} Etsy products. "
            f"The most common missing ingredient among premium products is {analysis['missing'][0] if analysis['missing'] else 'None'}. "
            f"Market data suggests a target price of ${market['est_price']:.2f} with {market['competition'].lower()} competition."
        )
        self.insights_text.setText(summary)

    def on_product_double_clicked(self, item):
        row = item.row()
        url_item = self.matching_table.item(row, 2)
        url = url_item.data(Qt.UserRole)
        if not url:
            # Try current item
            url = item.data(Qt.UserRole)
            
        if url:
            open_etsy_url(url=url)

    def export_csv(self):
        if not self.current_results:
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "formula_comparison.csv", "CSV Files (*.csv)")
        if file_path:
            try:
                with open(file_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(["Similarity %", "Match Score", "Product Name", "Shop", "Price", "Rating", "Reviews"])
                    for r in self.current_results:
                        writer.writerow([f"{r['similarity']:.1f}%", r['score'], r['title'], r['shop'], r['price'], r['rating'], r['review_count']])
            except Exception as e:
                print(f"Error exporting CSV: {e}")

    def export_pdf(self):
        if not self.current_results:
            return
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Report", "formula_report.txt", "Text Files (*.txt);;All Files (*)")
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("FORMULA COMPARISON REPORT\n")
                    f.write("="*30 + "\n\n")
                    f.write(f"Insights:\n{self.insights_text.text()}\n\n")
                    f.write(f"Market Analysis:\n{self.lbl_segments.text()}\n")
                    f.write(f"Est. Price: {self.lbl_est_price.text()}\n")
                    f.write(f"Competition: {self.lbl_competition.text()}\n\n")
                    f.write("Top Matches:\n")
                    for r in self.current_results[:10]:
                        f.write(f"- {r['title']} ({r['similarity']:.1f}% Match) - ${r['price']}\n")
            except Exception as e:
                print(f"Error exporting report: {e}")

    def save_history(self):
        text = self.input_text.toPlainText()
        if not text:
            return
        normalized = self.extractor.extract(text)
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Save Formula", "Formula Name:")
        if ok and name:
            self.repository.save_formula_history(name, normalized, "Comparison History Save")

    def clear_results(self):
        self.matching_table.setRowCount(0)
        self.lbl_common.setText("—")
        self.lbl_missing.setText("—")
        self.lbl_unique.setText("—")
        self.lbl_pairings.setText("—")
        self.lbl_surfactants.setText("—")
        self.lbl_conditioners.setText("—")
        self.lbl_oils.setText("—")
        self.lbl_butters.setText("—")
        self.lbl_segments.setText("—")
        self.lbl_est_price.setText("—")
        self.lbl_competition.setText("—")
        self.lbl_avg_rating.setText("—")
        self.lbl_avg_reviews.setText("—")
        self.lbl_confidence.setText("—")
        self.lbl_analyzed.setText("—")
        self.insights_text.setText("Run comparison to see insights.")

