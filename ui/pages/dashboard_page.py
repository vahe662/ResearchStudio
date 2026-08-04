from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import add_help_to_layout
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation

class DashboardPage(BasePage):
    def __init__(self, analytics_service):
        super().__init__()

        self.analytics_service = analytics_service

        layout = QVBoxLayout(self)
        add_help_to_layout(layout, "dashboard", "Research Studio Dashboard")

        self.loading_label = QLabel("Loading Dashboard...")
        self.loading_label.setStyleSheet("color: #3498db; font-weight: bold;")
        self.loading_label.setVisible(False)
        layout.addWidget(self.loading_label)

        self.products = QLabel()
        self.shops = QLabel()
        self.average_price = QLabel()
        self.total_reviews = QLabel()
        layout.addWidget(self.products)
        layout.addWidget(self.shops)
        layout.addWidget(self.average_price)
        layout.addWidget(self.total_reviews)

        layout.addStretch()
        # self.refresh() - removed to prevent double refresh on load

    def refresh(self):
        super().refresh()
        
        self.loading_label.setVisible(True)
        self.worker_manager.submit(
            self.analytics_service.summary, 
            name="dashboard_summary",
            owner=self,
            generation=self.generation,
            callback=self._on_summary_loaded
        )

    @Instrumentation.trace
    def _on_summary_loaded(self, summary):
        if not self.loading_label: return
        self.loading_label.setVisible(False)
        try:
            if self.products: self.products.setText(f"Total Products: {summary['products']:,}")
            if self.shops: self.shops.setText(f"Total Shops: {summary['shops']:,}")
            price = summary["average_price"]
            if self.average_price:
                self.average_price.setText(f"Average Price: ${price:.2f}" if price is not None else "Average Price: —")
            if self.total_reviews:
                self.total_reviews.setText(f"Total Reviews: {summary['total_reviews']:,}")
        except Exception as e:
            self.logger.error(f"Error in _on_summary_loaded: {e}")
