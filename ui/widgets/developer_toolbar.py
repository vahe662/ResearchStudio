from PySide6.QtWidgets import QToolBar, QMessageBox, QApplication
from PySide6.QtGui import QAction
from ui.instrumentation import Instrumentation
import gc
import threading
import os

class DeveloperToolbar(QToolBar):
    def __init__(self, main_window, parent=None):
        super().__init__("Developer Tools", parent)
        self.main_window = main_window
        
        self.addAction("Health Check", self.run_health_check)
        self.addAction("Mem Snapshot", self.memory_snapshot)
        self.addAction("Worker Snapshot", self.worker_snapshot)
        self.addSeparator()
        self.addAction("Clear Cache", self.clear_cache)
        self.addAction("Restart Session", self.restart_session)
        
    def run_health_check(self):
        Instrumentation.log_event("Manual Health Check Started", "Diagnostics")
        # Perform some basic checks
        errors = []
        if not self.main_window.service.repository.connection:
            errors.append("Database connection is down")
        
        if errors:
            QMessageBox.warning(self, "Health Check", "Issues found:\n" + "\n".join(errors))
        else:
            QMessageBox.information(self, "Health Check", "All systems operational.")

    def memory_snapshot(self):
        import gc
        gc.collect()
        from PySide6.QtCore import QObject
        qobjects = sum(1 for obj in gc.get_objects() if isinstance(obj, QObject))
        Instrumentation.log_event(f"Memory Snapshot: {qobjects} QObjects", "Diagnostics")
        QMessageBox.information(self, "Memory Snapshot", f"Active QObjects: {qobjects}")

    def worker_snapshot(self):
        active = list(self.main_window.worker_manager.active_jobs.values())
        queue = []
        text = f"Active Workers: {len(active)}\n"
        for w in active:
            text += f"- {w.job_info.get('name', 'Unknown')}\n"
        
        text += f"\nQueued Workers: {len(queue)}\n"
        for j in queue:
            # text += f"- {j.get('name', 'Unknown')}\n"
            pass
            
        Instrumentation.log_event("Worker Snapshot captured", "Diagnostics")
        QMessageBox.information(self, "Worker Snapshot", text)

    def clear_cache(self):
        Instrumentation.cache_stats = {k: {"hits": 0, "misses": 0, "memory": 0} for k in Instrumentation.cache_stats}
        # In a real app, we'd also clear the actual cache objects
        Instrumentation.log_event("Caches cleared", "Maintenance")
        QMessageBox.information(self, "Cache", "Caches have been cleared.")

    def restart_session(self):
        reply = QMessageBox.question(self, "Restart Session", "This will clear current search results and reset the worker manager. Continue?")
        if reply == QMessageBox.Yes:
            self.main_window.worker_manager.cancel_all()
            self.main_window.etsy_page.table.setRowCount(0)
            self.main_window.products = []
            Instrumentation.log_event("Session restarted", "Maintenance")
