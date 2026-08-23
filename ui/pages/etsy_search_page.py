from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
)

from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import add_help_to_layout
from ui.widgets.listing_details_panel import ListingDetailsPanel
from ui.widgets.results_table import ResultsTable


class EtsySearchPage(BasePage):
    def __init__(self, repository):
        super().__init__()

        self.repository = repository

        #
        # Keyword
        #
        keyword_layout = QHBoxLayout()

        keyword_label = QLabel("Keyword:")

        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("handmade soap")

        keyword_layout.addWidget(keyword_label)
        keyword_layout.addWidget(self.keyword)

        #
        # Pages
        #
        pages_layout = QHBoxLayout()

        pages_label = QLabel("Pages:")

        self.pages = QSpinBox()
        self.pages.setRange(1, 500)
        self.pages.setValue(10)

        pages_layout.addWidget(pages_label)
        pages_layout.addWidget(self.pages)

        #
        # Search Button
        #
        self.search_button = QPushButton("Search Etsy")

        #
        # Results
        #
        self.table = ResultsTable()

        # One details panel only.
        # It receives the existing shared repository.
        self.details = ListingDetailsPanel(repository)
        self.details.setMinimumWidth(280)

        self.table.productSelected.connect(
            self.details.display_product
        )

        #
        # Splitter
        #
        splitter = QSplitter()

        splitter.addWidget(self.table)
        splitter.addWidget(self.details)

        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([850, 320])

        #
        # Main Layout
        #
        layout = QVBoxLayout(self)

        add_help_to_layout(
            layout,
            "etsy_search",
            "Etsy Search",
        )

        layout.addLayout(keyword_layout)
        layout.addLayout(pages_layout)
        layout.addWidget(self.search_button)
        layout.addWidget(splitter)

    def on_enter(self):
        super().on_enter()
        self.details._active = True

    def on_leave(self):
        super().on_leave()
        self.details._active = False

    def refresh(self):
        super().refresh()
        # No automatic data load for search page,
        # it's user triggered.