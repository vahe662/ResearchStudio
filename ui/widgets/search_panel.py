from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QHBoxLayout,
)


class SearchPanel(QWidget):

    search_requested = Signal(str, int)

    def __init__(self):
        super().__init__()

        layout = QHBoxLayout(self)

        keyword_label = QLabel("Keyword:")

        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("handmade soap")

        pages_label = QLabel("Pages:")

        self.pages = QSpinBox()
        self.pages.setRange(1, 500)
        self.pages.setValue(10)

        self.search_button = QPushButton("Search Etsy")
        self.search_button.clicked.connect(self.on_search)

        layout.addWidget(keyword_label)
        layout.addWidget(self.keyword)

        layout.addWidget(pages_label)
        layout.addWidget(self.pages)

        layout.addWidget(self.search_button)

    def on_search(self):
        keyword = self.keyword.text().strip()
        pages = self.pages.value()
        
        from ui.debug.debug_manager import DebugManager
        DebugManager.instance().signals().register_signal("SearchPanel.search_requested")
        DebugManager.instance().signals().signal_emitted("SearchPanel.search_requested", {"keyword": keyword, "pages": pages})
        
        self.search_requested.emit(keyword, pages)
