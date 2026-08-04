from ui.instrumentation import Instrumentation
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QWidget, QLabel, QProgressBar,
    QCheckBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QScrollArea, QFrame, QGridLayout, QFileDialog
)
from PySide6.QtGui import QColor, QFont
import time
import os
from ui.widgets.base_widgets import StandardDock
from ui.utils import SCRAPER_SIGNALS

class ScraperMonitorDock(StandardDock):
    def __init__(self, parent=None):
        super().__init__("Scraper Monitor", parent, help_key="scraper_monitor")
        self.setObjectName("scraperMonitorDock")
        self.setMinimumWidth(500)
        
        self.log_messages = []
        self.last_stats = None
        self.last_crawl_data = None
        self.auto_scroll = True
        self.start_time = None
        
        self._setup_ui()
        self._connect_signals()
        
    def _setup_ui(self):
        # 1. Scraper Status
        status_group = self._create_section("SCRAPER STATUS")
        status_layout = QGridLayout(status_group)
        
        self.stats_labels = {}
        stats_fields = [
            ("Keyword", "keyword"), ("Current Page", "current_page"), ("Total Pages", "total_pages"),
            ("Rendered IDs Found", "rendered"), ("Shadow IDs Found", "shadow"), ("Listings Discovered", "discovered"),
            ("Queued", "queued"), ("Already Cached", "skipped"), ("Downloading", "downloading"),
            ("Downloaded", "downloaded"), ("Succeeded", "succeeded"), ("Failed", "failed"),
            ("Duplicates", "duplicates"), ("Filtered", "filtered"), ("Remaining Queue", "queued"),
            ("Success Rate", "success_rate"), ("Elapsed Time", "elapsed_time"), ("Average Download Time", "avg_download_time"),
            ("Requests Per Minute", "rpm")
        ]
        
        for i, (label_text, key) in enumerate(stats_fields):
            row = i // 2
            col = (i % 2) * 2
            status_layout.addWidget(QLabel(f"{label_text}:"), row, col)
            val_label = QLabel("---")
            val_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            status_layout.addWidget(val_label, row, col + 1)
            self.stats_labels[key] = val_label
            
        self.main_layout.addWidget(status_group)
        
        # 2. Progress
        progress_group = self._create_section("PROGRESS")
        progress_layout = QVBoxLayout(progress_group)
        
        self.overall_progress = QProgressBar()
        self.overall_progress.setRange(0, 100)
        progress_layout.addWidget(self.overall_progress)
        
        self.current_listing_label = QLabel("Current Listing: ---")
        self.current_url_label = QLabel("URL: ---")
        self.current_url_label.setOpenExternalLinks(True)
        self.current_id_label = QLabel("ID: ---")
        
        for lbl in [self.current_listing_label, self.current_url_label, self.current_id_label]:
            lbl.setStyleSheet("font-size: 11px; color: #7f8c8d;")
            lbl.setWordWrap(True)
            progress_layout.addWidget(lbl)
            
        self.main_layout.addWidget(progress_group)
        
        # 3. Event Log
        log_group = self._create_section("EVENT LOG")
        log_layout = QVBoxLayout(log_group)
        
        # Filters
        filter_layout = QHBoxLayout()
        self.filters = {}
        for level in ["INFO", "WARNING", "ERROR", "DOWNLOAD", "CACHE", "DATABASE", "PARSER", "AI"]:
            cb = QCheckBox(level)
            cb.setChecked(True)
            cb.stateChanged.connect(self._refresh_log_display)
            filter_layout.addWidget(cb)
            self.filters[level] = cb
        log_layout.addLayout(filter_layout)
        
        # Log Table
        self.log_table = QTableWidget(0, 4)
        self.log_table.setHorizontalHeaderLabels(["Time", "Level", "Source", "Message"])
        self.log_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.log_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.log_table.setStyleSheet("font-family: 'Consolas', monospace; font-size: 11px;")
        log_layout.addWidget(self.log_table)
        
        # Controls
        controls_layout = QHBoxLayout()
        self.clear_btn = QPushButton("Clear Log")
        self.pause_scroll_btn = QPushButton("Pause Auto Scroll")
        self.copy_btn = QPushButton("Copy Selected")
        self.save_btn = QPushButton("Save Log")
        self.open_folder_btn = QPushButton("Open Log Folder")
        
        for btn in [self.clear_btn, self.pause_scroll_btn, self.copy_btn, self.save_btn, self.open_folder_btn]:
            controls_layout.addWidget(btn)
            
        self.clear_btn.clicked.connect(self.clear_log)
        self.pause_scroll_btn.clicked.connect(self.toggle_auto_scroll)
        self.copy_btn.clicked.connect(self._copy_selected)
        self.save_btn.clicked.connect(self._save_log)
        self.open_folder_btn.clicked.connect(self._open_log_folder)
        
        log_layout.addLayout(controls_layout)
        self.main_layout.addWidget(log_group)
        
    def _connect_signals(self):
        SCRAPER_SIGNALS.log_record.connect(self._add_log_record)
        SCRAPER_SIGNALS.stats_updated.connect(self.update_stats)
        SCRAPER_SIGNALS.crawl_started.connect(self._on_crawl_started)
        SCRAPER_SIGNALS.crawl_finished.connect(self._on_crawl_finished)
        
    def _on_crawl_started(self, data):
        self.last_crawl_data = data
        if not self._active:
            return
        self.start_time = data.get("start_time", time.time())
        self.stats_labels["keyword"].setText(data.get("keyword", "---"))
        self.stats_labels["total_pages"].setText(str(data.get("total_pages", "---")))
        self.overall_progress.setValue(0)
        
    def refresh(self):
        super().refresh()
        if not self._active:
            return
        self._refresh_log_display()
        if self.last_crawl_data:
            self._on_crawl_started(self.last_crawl_data)
        if self.last_stats:
            self.update_stats(self.last_stats)

    def update_stats(self, stats):
        self.last_stats = stats
        if not self._active:
            return
        for key, val in stats.items():
            if key in self.stats_labels:
                text = str(val)
                if key == "elapsed_time":
                    text = f"{val:.1f}s"
                elif key == "avg_download_time":
                    text = f"{val:.2f}s"
                elif key == "rpm":
                    text = f"{val:.1f}"
                elif key == "success_rate":
                    text = f"{val:.1f}%"
                self.stats_labels[key].setText(text)
        
        if "current_title" in stats:
            self.current_listing_label.setText(f"Current Listing: {stats['current_title']}")
        if "current_url" in stats:
            self.current_url_label.setText(f"URL: {stats['current_url']}")
        if "current_listing_id" in stats:
            self.current_id_label.setText(f"ID: {stats['current_listing_id']}")
            
        # Update progress
        if "discovered" in stats and stats["discovered"] > 0:
            processed = stats.get("succeeded", 0) + stats.get("failed", 0)
            progress = int((processed / stats["discovered"]) * 100)
            self.overall_progress.setValue(progress)

    def _add_log_record(self, record):
        if not self._active:
            # We still want to keep the record in memory, but not update the UI
            msg = record["message"].upper()
            level = record["level"]
            category = level
            if "[CACHE]" in msg: category = "CACHE"
            elif "[DOWNLOAD]" in msg: category = "DOWNLOAD"
            elif "[SUCCESS]" in msg: category = "SUCCESS"
            elif "[FAILED]" in msg: category = "ERROR"
            elif "DATABASE" in record["source"].upper() or "[DATABASE]" in msg: category = "DATABASE"
            elif "PARSER" in record["source"].upper() or "[PARSER]" in msg: category = "PARSER"
            elif "AI" in record["source"].upper() or "[AI]" in msg: category = "AI"
            record["category"] = category
            self.log_messages.append(record)
            if len(self.log_messages) > 1000:
                self.log_messages.pop(0)
            return

        # Determine category/level
        msg = record["message"].upper()
        level = record["level"]
        
        category = level
        if "[CACHE]" in msg: category = "CACHE"
        elif "[DOWNLOAD]" in msg: category = "DOWNLOAD"
        elif "[SUCCESS]" in msg: category = "SUCCESS"
        elif "[FAILED]" in msg: category = "ERROR"
        elif "DATABASE" in record["source"].upper() or "[DATABASE]" in msg: category = "DATABASE"
        elif "PARSER" in record["source"].upper() or "[PARSER]" in msg: category = "PARSER"
        elif "AI" in record["source"].upper() or "[AI]" in msg: category = "AI"
        
        record["category"] = category
        self.log_messages.append(record)
        
        # Limit memory
        if len(self.log_messages) > 1000:
            self.log_messages.pop(0)
            
        # Add to table if not filtered
        if category in self.filters and self.filters[category].isChecked():
            self._insert_log_row(record)
            
            # Limit table rows to 1000
            if self.log_table.rowCount() > 1000:
                self.log_table.removeRow(0)
                
            if self.auto_scroll:
                self.log_table.scrollToBottom()

    def _insert_log_row(self, record):
        # Color Mapping
        colors = {
            "INFO": QColor("#7f8c8d"),
            "SUCCESS": QColor("#27ae60"),
            "WARNING": QColor("#f39c12"),
            "ERROR": QColor("#e74c3c"),
            "CACHE": QColor("#2980b9"),
            "DOWNLOAD": QColor("#16a085"),
            "DATABASE": QColor("#8e44ad"),
            "PARSER": QColor("#d35400"),
            "AI": QColor("#2c3e50")
        }
        
        row = self.log_table.rowCount()
        self.log_table.insertRow(row)
        
        cat = record["category"]
        items = [
            QTableWidgetItem(record["time"]),
            QTableWidgetItem(cat),
            QTableWidgetItem(record["source"]),
            QTableWidgetItem(record["message"])
        ]
        
        color = colors.get(cat, colors["INFO"])
        for item in items:
            item.setForeground(color)
            
        self.log_table.setItem(row, 0, items[0])
        self.log_table.setItem(row, 1, items[1])
        self.log_table.setItem(row, 2, items[2])
        self.log_table.setItem(row, 3, items[3])

    def _refresh_log_display(self):
        if not self.log_table: return
        try:
            self.log_table.blockSignals(True)
            self.log_table.setUpdatesEnabled(False)
            
            header = self.log_table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.log_table.setSortingEnabled(False)
            self.log_table.setRowCount(0)
            
            for record in self.log_messages:
                cat = record["category"]
                if cat in self.filters and not self.filters[cat].isChecked():
                    continue
                self._insert_log_row(record)
                
            header.setSectionResizeMode(3, QHeaderView.Stretch)
            for column in range(3):
                header.setSectionResizeMode(column, QHeaderView.Interactive)
                
            if self.auto_scroll:
                self.log_table.scrollToBottom()
            self.log_table.setSortingEnabled(True)
        except Exception as e:
            self.logger.error(f"Error in _refresh_log_display: {e}")
        finally:
            self.log_table.setUpdatesEnabled(True)
            self.log_table.blockSignals(False)

    def clear_log(self):
        self.log_messages = []
        self.log_table.setRowCount(0)

    def toggle_auto_scroll(self):
        self.auto_scroll = not self.auto_scroll
        self.pause_scroll_btn.setText("Resume Auto Scroll" if not self.auto_scroll else "Pause Auto Scroll")

    def _copy_selected(self):
        selected = self.log_table.selectedItems()
        if not selected: return
        
        rows = sorted(list(set(i.row() for i in selected)))
        lines = []
        for r in rows:
            line = f"{self.log_table.item(r, 0).text()} [{self.log_table.item(r, 1).text()}] {self.log_table.item(r, 2).text()}: {self.log_table.item(r, 3).text()}"
            lines.append(line)
            
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText("\n".join(lines))

    def _save_log(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Log", "scraper_log.txt", "Text Files (*.txt)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                for r in self.log_messages:
                    f.write(f"{r['time']} [{r['category']}] {r['source']}: {r['message']}\n")

    def _open_log_folder(self):
        log_dir = os.path.dirname(os.path.abspath("research_studio.log"))
        import webbrowser
        webbrowser.open(f"file:///{log_dir}")

    def _on_crawl_finished(self, data):
        stats = data.get("stats", {})
        summary = (
            f"--- CRAWL SUMMARY ---\n"
            f"Pages Crawled: {self.stats_labels['current_page'].text()}\n"
            f"Listings Found: {stats.get('discovered', 0)}\n"
            f"New Listings: {stats.get('parsed', 0)}\n"
            f"Duplicates: {stats.get('skipped', 0)}\n"
            f"Downloads: {stats.get('downloaded', 0)}\n"
            f"Failures: {stats.get('failed', 0)}\n"
            f"Average Response Time: {data.get('avg_download_time', 0):.2f}s\n"
            f"Average Parse Time: {data.get('avg_parse_time', 0):.2f}s\n"
            f"Coverage: {stats.get('coverage', 0):.1f}%"
        )
        self._add_log_record({
            "time": time.strftime("%H:%M:%S"),
            "level": "SUCCESS",
            "source": "ScraperMonitor",
            "message": summary
        })
        self.overall_progress.setValue(100)
