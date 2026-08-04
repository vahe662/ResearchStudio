from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


class NavigationPanel(QWidget):
    pageRequested = Signal(str)

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)

        title = QLabel("Research Studio")
        layout.addWidget(title)

        layout.addSpacing(20)

        self.dashboard_button = QPushButton("Dashboard")
        self.research_button = QPushButton("Research")
        self.listings_button = QPushButton("Listings")
        self.shops_button = QPushButton("Shops")
        self.ingredients_button = QPushButton("Ingredients")
        self.analytics_button = QPushButton("Analytics")
        self.projects_button = QPushButton("Projects")
        self.suppliers_button = QPushButton("Suppliers")
        self.settings_button = QPushButton("Settings")

        buttons = [
            (self.dashboard_button, "dashboard"),
            (self.research_button, "research"),
            (self.listings_button, "listings"),
            (self.shops_button, "shops"),
            (self.ingredients_button, "ingredients"),
            (self.analytics_button, "analytics"),
            (self.projects_button, "projects"),
            (self.suppliers_button, "suppliers"),
            (self.settings_button, "settings"),
        ]

        for button, page in buttons:
            layout.addWidget(button)
            button.clicked.connect(
                lambda checked=False, p=page: self.pageRequested.emit(p)
            )

        layout.addStretch()
