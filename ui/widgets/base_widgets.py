from PySide6.QtCore import Qt, Signal, QModelIndex, QSortFilterProxyModel
from PySide6.QtWidgets import (
    QDockWidget, QVBoxLayout, QWidget, QLabel, QLineEdit, 
    QTableWidget, QTableWidgetItem, QHeaderView, QMenu,
    QFrame, QHBoxLayout, QProgressBar, QApplication, QPushButton
)
from PySide6.QtGui import QAction, QGuiApplication
from ui.instrumentation import Instrumentation
import csv
import time
from ui.utils import open_etsy_url

def add_help_to_layout(layout, help_key, title=""):
    """Helper to add a help icon to a page layout."""
    from ui.widgets.help_dialog import HelpDialog
    
    header_widget = QWidget()
    h_layout = QHBoxLayout(header_widget)
    h_layout.setContentsMargins(0, 0, 0, 5)
    
    if title:
        label = QLabel(f"<b>{title}</b>")
        label.setStyleSheet("font-size: 18px;")
        h_layout.addWidget(label)
    
    h_layout.addStretch()
    
    help_btn = QPushButton("ⓘ")
    help_btn.setFixedSize(24, 24)
    help_btn.setToolTip("View Help (F1)")
    help_btn.setFlat(True)
    help_btn.setCursor(Qt.PointingHandCursor)
    help_btn.setStyleSheet("font-size: 16px; font-weight: bold; color: #3498db; border: none;")
    help_btn.clicked.connect(lambda: HelpDialog.show_help(help_key))
    h_layout.addWidget(help_btn)
    
    if isinstance(layout, QVBoxLayout):
        layout.insertWidget(0, header_widget)
    else:
        layout.addWidget(header_widget)

class StandardDockTitleBar(QWidget):
    """Custom title bar for docks with a help icon."""
    def __init__(self, title, help_key, dock_widget):
        super().__init__(dock_widget)
        self.dock_widget = dock_widget
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 5, 2)
        layout.setSpacing(5)
        
        self.title_label = QLabel(f"<b>{title}</b>")
        layout.addWidget(self.title_label)
        
        layout.addStretch()
        
        from ui.widgets.help_dialog import HelpDialog
        self.help_btn = QPushButton("ⓘ")
        self.help_btn.setFixedSize(20, 20)
        self.help_btn.setToolTip("View Help (F1)")
        self.help_btn.setFlat(True)
        self.help_btn.setCursor(Qt.PointingHandCursor)
        self.help_btn.setStyleSheet("font-weight: bold; color: #3498db; border: none;")
        self.help_btn.clicked.connect(lambda: HelpDialog.show_help(help_key))
        layout.addWidget(self.help_btn)
        
        # Add a small spacer to avoid overlap with float/close buttons if they were there
        # but custom title bars replace everything, so we should probably add float/close
        # if we want them. However, standard Research Studio docks don't seem to rely on them much.
        # Actually, QDockWidget features might still work if we handle them.
        # For now, let's keep it simple.

from ui.workers.worker_manager import WorkerManager
import logging

class StandardDock(QDockWidget):
    """Base class for all dock widgets to ensure consistent styling and help support."""
    def __init__(self, title, parent=None, help_key=None):
        super().__init__(title, parent)
        self.worker_manager = WorkerManager.instance()
        self.generation = 0
        self._active = False
        self.logger = logging.getLogger(self.__class__.__name__)
        
        self.setMinimumWidth(400)
        self.help_key = help_key
        
        if help_key:
            self.title_bar = StandardDockTitleBar(title, help_key, self)
            self.setTitleBarWidget(self.title_bar)
        
        # Consistent header styling is handled by the main window's stylesheet,
        # but we can ensure internal layout consistency here.
        self.content = QWidget()
        self.main_layout = QVBoxLayout(self.content)
        self.main_layout.setContentsMargins(10, 10, 10, 10)
        self.main_layout.setSpacing(10)
        self.setWidget(self.content)
        
        # Loading indicator
        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0) # Busy indicator
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedHeight(4)
        self.loading_bar.setVisible(False)
        self.main_layout.insertWidget(0, self.loading_bar)

    @Instrumentation.trace
    def on_enter(self):
        self.logger.info("on_enter()")
        self._active = True
        self.refresh()

    @Instrumentation.trace
    def on_leave(self):
        self.logger.info("on_leave()")
        self._active = False
        self.cancel_pending_work()

    @Instrumentation.trace
    def refresh(self):
        self.logger.info("refresh()")
        if not self.isVisible():
            self.logger.info("refresh() - SKIP: Hidden")
            return
        self.generation += 1

    def cancel_pending_work(self):
        pass

    def destroy(self):
        self.on_leave()
        self.deleteLater()

    def set_loading(self, is_loading: bool):
        self.loading_bar.setVisible(is_loading)
        self.content.setEnabled(not is_loading)

    def _create_section(self, title, color="#2c3e50"):
        group = QFrame()
        group.setFrameStyle(QFrame.StyledPanel | QFrame.Sunken)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(8, 8, 8, 8)
        header = QLabel(f"<b>{title}</b>")
        header.setStyleSheet(f"font-size: 13px; color: {color}; margin-bottom: 5px;")
        layout.addWidget(header)
        return group

class EnhancedTable(QTableWidget):
    """QTableWidget with sorting, right-click menus, search, and 'No Data' support."""
    def __init__(self, rows=0, cols=0, parent=None):
        super().__init__(rows, cols, parent)
        self.setSortingEnabled(True)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.setAlternatingRowColors(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)
        self.itemDoubleClicked.connect(self._on_item_double_clicked)
        
        self.itemSelectionChanged.connect(self._trace_selection_changed)
        self.currentItemChanged.connect(self._trace_current_item_changed)
        self.itemChanged.connect(self._trace_item_changed)
        self.cellChanged.connect(self._trace_cell_changed)
        
        self.no_data_label = QLabel("No data available", self)
        self.no_data_label.setAlignment(Qt.AlignCenter)
        self.no_data_label.setStyleSheet("color: #7f8c8d; font-style: italic;")
        self.no_data_label.setVisible(False)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.no_data_label.setGeometry(self.viewport().rect())

    def setRowCount(self, rows):
        super().setRowCount(rows)
        self.no_data_label.setVisible(rows == 0)

    def setItem(self, row, column, item):
        super().setItem(row, column, item)
        self.no_data_label.setVisible(False)

    def sortItems(self, column, order=Qt.AscendingOrder):
        super().sortItems(column, order)

    @Instrumentation.trace
    def _trace_selection_changed(self): pass
    
    @Instrumentation.trace
    def _trace_current_item_changed(self, current, previous): pass
    
    @Instrumentation.trace
    def _trace_item_changed(self, item): pass
    
    @Instrumentation.trace
    def _trace_cell_changed(self, row, col): pass

    def show_context_menu(self, pos):
        menu = QMenu(self)
        
        copy_action = QAction("Copy Selected", self)
        copy_action.triggered.connect(self.copy_selection)
        menu.addAction(copy_action)
        
        # Check if we have an Etsy URL in UserRole
        item = self.itemAt(pos)
        if item:
            row = item.row()
            # Try to find a URL in current item or column 0
            url = item.data(Qt.UserRole)
            if not url or not (isinstance(url, str) and url.startswith("http")):
                url = self.item(row, 0).data(Qt.UserRole)
                
            if url and isinstance(url, str) and url.startswith("http"):
                open_action = QAction("Open Etsy", self)
                open_action.triggered.connect(lambda: open_etsy_url(url=url))
                menu.addAction(open_action)
        
        export_action = QAction("Export Selected to CSV", self)
        export_action.triggered.connect(self.export_selected)
        menu.addAction(export_action)
        
        menu.exec(self.viewport().mapToGlobal(pos))

    def _on_item_double_clicked(self, item):
        # Try current item first, then column 0
        url = item.data(Qt.UserRole)
        if not url or not (isinstance(url, str) and url.startswith("http")):
            url = self.item(item.row(), 0).data(Qt.UserRole)
            
        if url and isinstance(url, str) and url.startswith("http"):
            open_etsy_url(url=url)

    def copy_selection(self):
        selection = self.selectedRanges()
        if not selection:
            return
        
        rows = sorted(list(set(range(selection[0].topRow(), selection[0].bottomRow() + 1))))
        cols = sorted(list(set(range(selection[0].leftColumn(), selection[0].rightColumn() + 1))))
        
        output = []
        for r in rows:
            row_data = []
            for c in cols:
                item = self.item(r, c)
                row_data.append(item.text() if item else "")
            output.append("\t".join(row_data))
        
        QGuiApplication.clipboard().setText("\n".join(output))

    def export_selected(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export Selection", "selection_export.csv", "CSV Files (*.csv)")
        if not path:
            return
            
        selection = self.selectedRanges()
        if not selection:
            return
            
        rows = sorted(list(set(range(selection[0].topRow(), selection[0].bottomRow() + 1))))
        cols = sorted(list(set(range(selection[0].leftColumn(), selection[0].rightColumn() + 1))))
        
        try:
            with open(path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                # Header
                header = [self.horizontalHeaderItem(c).text() for c in cols]
                writer.writerow(header)
                for r in rows:
                    row_data = [self.item(r, c).text() if self.item(r, c) else "" for c in cols]
                    writer.writerow(row_data)
        except Exception as e:
            print(f"Export failed: {e}")

class TableFilterWidget(QWidget):
    """A search box that filters a linked EnhancedTable."""
    def __init__(self, table: EnhancedTable, parent=None):
        super().__init__(parent)
        self.table = table
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter table...")
        self.search_box.textChanged.connect(self.apply_filter)
        layout.addWidget(self.search_box)
        
    @Instrumentation.trace
    def apply_filter(self, text):
        text = text.lower()
        for i in range(self.table.rowCount()):
            match = False
            for j in range(self.table.columnCount()):
                item = self.table.item(i, j)
                if item and text in item.text().lower():
                    match = True
                    break
            self.table.setRowHidden(i, not match)
