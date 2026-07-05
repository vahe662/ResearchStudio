from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QSpinBox,
    QTableWidget,
    QVBoxLayout,
    QHBoxLayout,
)


class SearchPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout()

        # Keyword
        keyword_layout = QHBoxLayout()

        keyword_layout.addWidget(QLabel("Keyword"))

        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("handmade soap")

        keyword_layout.addWidget(self.keyword)

        layout.addLayout(keyword_layout)

        # Pages
        pages_layout = QHBoxLayout()

        pages_layout.addWidget(QLabel("Pages"))

        self.pages = QSpinBox()
        self.pages.setRange(1, 500)
        self.pages.setValue(10)

        pages_layout.addWidget(self.pages)

        layout.addLayout(pages_layout)

        # Search button
        self.search_button = QPushButton("Search Etsy")

        layout.addWidget(self.search_button)

        # Results table
        self.table = QTableWidget()

        self.table.setColumnCount(3)

        self.table.setHorizontalHeaderLabels([
            "Title",
            "Price",
            "Shop"
        ])

        layout.addWidget(self.table)

        self.setLayout(layout)