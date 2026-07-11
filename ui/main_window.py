from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QHeaderView
from PySide6.QtWidgets import (
    QToolBar,
    QProgressBar,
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

        # ===========================
        # Status Bar
        # ===========================

        self.statusBar().showMessage(
            "Ready | Database: Unknown | Provider: Offline"

        )
        # Progress Bar
        self.progress = QProgressBar()
        self.progress.setMinimum(0)
        self.progress.setMaximum(100)
        self.progress.setValue(0)
        self.progress.setFixedWidth(180)
        self.progress.setStyleSheet("""
        QProgressBar {
            border: 1px solid gray;
            border-radius: 4px;
            text-align: center;
        }

        QProgressBar::chunk {
            background-color: #2ecc71;
        }
        """)

        self.statusBar().addPermanentWidget(self.progress)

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
        self.keyword.returnPressed.connect(self.start_scraping)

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

        self.start_button = QPushButton("Search Etsy")
        self.start_button.clicked.connect(self.start_scraping)

        # ----------------------------
        # Results Table
        # ----------------------------

        self.table = QTableWidget()

        self.table.setColumnCount(6)

        self.table.setHorizontalHeaderLabels([
            "Title",
            "Price",
            "Shop",
            "Rating",
            "Reviews",
            "Listing ID"
        ])
        self.table.setSortingEnabled(True)
        self.table.cellDoubleClicked.connect(self.open_listing)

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

    def open_listing(self, row, column):

        item = self.table.item(row, 5)

        if item is None:
            return

        listing_id = item.text()

        url = f"https://www.etsy.com/listing/{listing_id}"

        QDesktopServices.openUrl(QUrl(url))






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

            self.statusBar().showMessage("Searching Etsy...")
            self.progress.setValue(5)

            self.start_button.setEnabled(False)
            self.start_button.setText("Searching...")
            products = self.service.search(keyword)
            self.progress.setValue(70)

            self.statusBar().showMessage(
                f"Ready | Found {len(products)} products | Provider: Offline"
            )


            self.table.clearContents()
            self.table.setRowCount(len(products))

            for row, product in enumerate(products):
                progress = int((row + 1) / len(products) * 100)
                self.progress.setValue(progress)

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

                self.table.setItem(
                    row,
                    3,
                    QTableWidgetItem(str(product.rating))
                )

                self.table.setItem(
                    row,
                    4,
                    QTableWidgetItem(str(product.review_count))
                )

                self.table.setItem(
                    row,
                    5,
                    QTableWidgetItem(product.listing_id)
                )


        except Exception as e:

            self.statusBar().showMessage("Error")

            QMessageBox.critical(
                self,
                "Error",
                str(e)
            )
        finally:

            self.start_button.setEnabled(True)
            self.start_button.setText("Search Etsy")
            self.progress.setValue(0)

