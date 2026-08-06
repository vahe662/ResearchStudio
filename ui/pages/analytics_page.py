import logging

from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QChart,
    QChartView,
    QValueAxis,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ui.instrumentation import Instrumentation
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import add_help_to_layout

logger = logging.getLogger(__name__)

class AnalyticsPage(BasePage):
    def __init__(self, analytics_service):
        super().__init__()
        logger.debug("AnalyticsPage.__init__()")
        self.analytics_service = analytics_service
        layout = QVBoxLayout(self)
        add_help_to_layout(layout, "analytics", "Market Analytics")

        self.metrics = {}
        cards = QGridLayout()
        for index, name in enumerate(("Saved Listings", "Distinct Shops", "Average Price", "Average Rating", "Total Reviews")):
            label = QLabel(f"{name}\n—")
            label.setStyleSheet("font-size: 16px; font-weight: bold; padding: 10px; border: 1px solid #c8c8c8; border-radius: 4px;")
            self.metrics[name] = label
            cards.addWidget(label, 0, index)
        layout.addLayout(cards)

        tabs = QTabWidget()
        tabs.addTab(self._build_price_tab(), "Price Analysis")
        tabs.addTab(self._build_keyword_tab(), "Keyword Intelligence")
        layout.addWidget(tabs)
        # self.refresh() - removed to prevent double refresh on load

    def _build_price_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        self.quartiles = QLabel()
        layout.addWidget(self.quartiles)
        splitter = QSplitter()
        self.histogram = QChartView()
        self.shop_chart = QChartView()
        for chart in (self.histogram, self.shop_chart):
            chart.setRenderHint(QPainter.Antialiasing)
            chart.setRubberBand(QChartView.RectangleRubberBand)
            splitter.addWidget(chart)
        splitter.setSizes([900, 900])
        layout.addWidget(splitter)
        return page

    def _build_keyword_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        controls = QHBoxLayout()
        self.keyword_inputs = [QLineEdit() for _ in range(3)]
        for input_box, placeholder in zip(self.keyword_inputs, ("Gift for Mom", "Handmade Soap", "Birthday Gift")):
            input_box.setPlaceholderText(placeholder)
            controls.addWidget(input_box)
        compare = QPushButton("Compare")
        compare.clicked.connect(self.refresh_keyword_comparison)
        controls.addWidget(compare)
        layout.addLayout(controls)
        self.keyword_table = QTableWidget(0, 6)
        self.keyword_table.setHorizontalHeaderLabels(["Keyword", "Competition", "Avg Rating", "Avg Reviews", "Avg Price", "Opportunity"])
        self.keyword_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.keyword_table.setAlternatingRowColors(True)
        layout.addWidget(self.keyword_table)
        layout.addWidget(QLabel("Most common terms in saved listing titles and descriptions"))
        self.top_keywords = QTableWidget(0, 2)
        self.top_keywords.setHorizontalHeaderLabels(["Keyword", "Occurrences"])
        self.top_keywords.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.top_keywords)
        return page

    @staticmethod
    def _bar_chart(title, labels, values, series_name):
        chart = QChart()
        chart.setTitle(title)
        series = QBarSeries()
        bar_set = QBarSet(series_name)
        bar_set.append(values)
        series.append(bar_set)
        chart.addSeries(series)
        axis_x = QBarCategoryAxis(); axis_x.append(labels)
        axis_y = QValueAxis(); axis_y.setMin(0); axis_y.setMax(max(values) * 1.15 if values else 1)
        chart.addAxis(axis_x, Qt.AlignBottom); chart.addAxis(axis_y, Qt.AlignLeft)
        series.attachAxis(axis_x); series.attachAxis(axis_y)
        chart.legend().setVisible(False)
        return chart

    def refresh(self):
        logger.info("AnalyticsPage.refresh() triggered")
        super().refresh()

        self.worker_manager.submit(
            self.analytics_service.summary, 
            name="analytics_summary", 
            owner=self,
            generation=self.generation,
            callback=self._on_summary_loaded
        )

        self.worker_manager.submit(
            self.analytics_service.price_distribution, 
            name="analytics_distribution", 
            owner=self,
            generation=self.generation,
            callback=self._on_distribution_loaded
        )

        self.worker_manager.submit(
            self.analytics_service.shop_averages, 
            name="analytics_shops", 
            owner=self,
            generation=self.generation,
            callback=self._on_shops_loaded
        )

        self.worker_manager.submit(
            self.analytics_service.top_keywords, 
            name="analytics_top_keywords", 
            owner=self,
            generation=self.generation,
            callback=self._on_top_keywords_loaded
        )

        self.refresh_keyword_comparison()

    @Instrumentation.trace
    def _on_summary_loaded(self, summary):
        logger.info("AnalyticsPage.on_worker_finished(analytics_summary)")
        if not self.metrics: return
        try:
            values = {"Saved Listings": f"{summary['products']:,}", "Distinct Shops": f"{summary['shops']:,}",
                      "Average Price": f"${summary['average_price']:.2f}" if summary['average_price'] is not None else "—",
                      "Average Rating": f"{summary['average_rating']:.2f}" if summary['average_rating'] is not None else "—",
                      "Total Reviews": f"{summary['total_reviews']:,}"}
            for name, value in values.items(): 
                if name in self.metrics:
                    self.metrics[name].setText(f"{name}\n{value}")
        except Exception as e:
            logger.error(f"Error in _on_summary_loaded: {e}")

    @Instrumentation.trace
    def _on_distribution_loaded(self, result):
        logger.info("AnalyticsPage.on_worker_finished(analytics_distribution)")
        if not self.histogram: return
        try:
            distribution, quartiles = result
            chart = self._bar_chart("Price Distribution", [item[0] for item in distribution], [item[1] for item in distribution], "Listings")
            self.histogram.setChart(chart)
            self.quartiles.setText("Median: {0}   |   Q1: {1}   |   Q3: {2}".format(*[
                f"${quartiles[key]:.2f}" if quartiles[key] is not None else "—" for key in ("median", "q1", "q3")]))
        except Exception as e:
            logger.error(f"Error in _on_distribution_loaded: {e}")

    @Instrumentation.trace
    def _on_shops_loaded(self, shops):
        logger.info("AnalyticsPage.on_worker_finished(analytics_shops)")
        if not self.shop_chart: return
        try:
            chart = self._bar_chart("Average Price by Shop", [item[0] for item in shops], [item[1] for item in shops], "Average Price")
            self.shop_chart.setChart(chart)
        except Exception as e:
            logger.error(f"Error in _on_shops_loaded: {e}")

    @Instrumentation.trace
    def _on_top_keywords_loaded(self, keywords):
        logger.info("AnalyticsPage.on_worker_finished(analytics_top_keywords)")
        if not self.top_keywords: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "TopKeywordsTable")
            self.top_keywords.blockSignals(True)
            self.top_keywords.setUpdatesEnabled(False)
            
            header = self.top_keywords.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.top_keywords.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.top_keywords.setRowCount(len(keywords))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for row, (word, count) in enumerate(keywords):
                self.top_keywords.setItem(row, 0, QTableWidgetItem(word))
                self.top_keywords.setItem(row, 1, QTableWidgetItem(str(count)))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(0, QHeaderView.Stretch)
            header.setSectionResizeMode(1, QHeaderView.Interactive)
            
            sort_restore_start = time.time()
            self.top_keywords.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.top_keywords.setUpdatesEnabled(True)
            self.top_keywords.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "TopKeywordsTable", 
                len(keywords), 2, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.top_keywords.setUpdatesEnabled(True)
            self.top_keywords.blockSignals(False)

    @Instrumentation.trace
    def refresh_keyword_comparison(self):
        logger.info("AnalyticsPage.load_data(keyword_comparison)")
        phrases = [field.text() or field.placeholderText() for field in self.keyword_inputs]
        self.worker_manager.submit(
            self.analytics_service.keyword_intelligence, 
            phrases, 
            name="analytics_intel", 
            owner=self,
            generation=self.generation,
            callback=self._on_intel_loaded
        )

    @Instrumentation.trace
    def _on_intel_loaded(self, rows):
        logger.info("AnalyticsPage.on_worker_finished(analytics_intel)")
        if not self.keyword_table: return
        
        import time
        total_start = time.time()
        
        try:
            Instrumentation.mark_ui_update_start(self, "KeywordIntelTable")
            self.keyword_table.blockSignals(True)
            self.keyword_table.setUpdatesEnabled(False)
            
            header = self.keyword_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            sort_start = time.time()
            self.keyword_table.setSortingEnabled(False)
            sort_duration = (time.time() - sort_start) * 1000
            
            row_count_start = time.time()
            self.keyword_table.setRowCount(len(rows))
            row_count_duration = (time.time() - row_count_start) * 1000
            
            set_item_start = time.time()
            for index, row in enumerate(rows):
                values = [row['keyword'], str(row['competition']), f"{row['rating']:.2f}", f"{row['reviews']:.0f}", f"${row['price']:.2f}", f"{row['opportunity']:.2f}"]
                for column, value in enumerate(values): 
                    self.keyword_table.setItem(index, column, QTableWidgetItem(value))
            set_item_duration = (time.time() - set_item_start) * 1000
            
            header.setSectionResizeMode(0, QHeaderView.Stretch)
            for column in range(1, 6):
                header.setSectionResizeMode(column, QHeaderView.Interactive)
            
            sort_restore_start = time.time()
            self.keyword_table.setSortingEnabled(True)
            sort_duration += (time.time() - sort_restore_start) * 1000
            
            self.keyword_table.setUpdatesEnabled(True)
            self.keyword_table.blockSignals(False)
            
            total_duration = (time.time() - total_start) * 1000
            
            Instrumentation.instrument_population(
                "KeywordIntelTable", 
                len(rows), 6, 
                row_count_duration, 
                set_item_duration, 
                sort_duration, 
                total_duration
            )
        finally:
            Instrumentation.mark_ui_update_end()
            self.keyword_table.setUpdatesEnabled(True)
            self.keyword_table.blockSignals(False)
