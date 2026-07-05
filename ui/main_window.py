from PySide6.QtGui import QAction

from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import (
    QToolBar,
    QSplitter,
    QMainWindow,
    QWidget,
    QLabel,
    QPushButton,
    QLineEdit,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
)

from services.etsy_service import EtsyService


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.service = EtsyService()

        self.setWindowTitle("Etsy Research Studio")
        # ===========================
        # Menu Bar
        # ===========================

        menu = self.menuBar()

        file_menu = menu.addMenu("File")
        search_menu = menu.addMenu("Search")
        database_menu = menu.addMenu("Database")
        reports_menu = menu.addMenu("Reports")
        tools_menu = menu.addMenu("Tools")
        help_menu = menu.addMenu("Help")

        self.resize(1100, 700)

        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout()
        central.setLayout(layout)
        # ===========================
        # Status Bar
        # ===========================

        self.statusBar().showMessage(
            "Ready | Database: Unknown | Provider: Offline"
        )

        # ===========================
        # Toolbar
        # ===========================

        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)

        search_action = QAction("Search", self)
        toolbar.addAction(search_action)

        export_action = QAction("Export", self)
        toolbar.addAction(export_action)

        reports_action = QAction("Reports", self)
        toolbar.addAction(reports_action)

        # ----------------------------
        # Keyword
        # ----------------------------

        keyword_layout = QHBoxLayout()

        keyword_label = QLabel("Keyword:")

        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("handmade soap")

        keyword_layout.addWidget(keyword_label)
        keyword_layout.addWidget(self.keyword)

        # ----------------------------
        # Pages
        # ----------------------------

        pages_layout = QHBoxLayout()

        pages_label = QLabel("Pages:")

        self.pages = QSpinBox()
        self.pages.setRange(1, 500)
        self.pages.setValue(10)

        pages_layout.addWidget(pages_label)
        pages_layout.addWidget(self.pages)

        # ----------------------------
        # Button
        # ----------------------------

        self.start_button = QPushButton("Start Scraping")
        self.start_button.clicked.connect(self.start_scraping)

        # ----------------------------
        # Results Table
        # ----------------------------

        self.table = QTableWidget()

        self.table.setColumnCount(3)

        self.table.setHorizontalHeaderLabels([
            "Title",
            "Price",
            "Shop"
        ])
        self.table.setSortingEnabled(True)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(0, QHeaderView.Stretch)

        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)

        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)


        self.table.setColumnWidth(0, 650)
        self.table.setColumnWidth(1, 80)
        self.table.setColumnWidth(2, 250)

        # ----------------------------
        # Layout
        # ----------------------------

        layout.addLayout(keyword_layout)
        layout.addLayout(pages_layout)
        layout.addWidget(self.start_button)
        layout.addWidget(self.table)

        central.setLayout(layout)

    def start_scraping(self):

        keyword = self.keyword.text().strip()

        if not keyword:
            QMessageBox.warning(
                self,
                "Missing Keyword",
                "Please enter a keyword."
            )
            return

        try:

            products = self.service.search(keyword)

            self.table.setRowCount(len(products))

            for row, product in enumerate(products):

                self.table.setItem(
                    row,
                    0,
                    QTableWidgetItem(product.title)
                )

                self.table.setItem(
                    row,
                    1,
                    QTableWidgetItem(f"${product.price:.2f}")
                )

                self.table.setItem(
                    row,
                    2,
                    QTableWidgetItem(product.shop)
                )

        except Exception as e:

            QMessageBox.critical(
                self,
                "Error",
                str(e)
            )