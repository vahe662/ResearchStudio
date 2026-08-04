from PySide6.QtWidgets import QWidget
from ui.workers.worker_manager import WorkerManager
from ui.instrumentation import Instrumentation
import logging

class BasePage(QWidget):
    def __init__(self):
        super().__init__()
        self.worker_manager = WorkerManager.instance()
        self.generation = 0
        self._active = False
        self.logger = logging.getLogger(self.__class__.__name__)

    @Instrumentation.trace
    def on_enter(self):
        """Called when the page is shown."""
        print(f"=========================\nENTER PAGE: {self.__class__.__name__}")
        self._active = True
        self.refresh()

    @Instrumentation.trace
    def on_leave(self):
        """Called when the page is hidden."""
        print(f"LEAVE PAGE: {self.__class__.__name__}\n=========================")
        self._active = False
        self.cancel_pending_work()

    @Instrumentation.trace
    def refresh(self):
        """Increment generation and start refresh logic."""
        if not self._active:
            self.logger.info("refresh() - SKIP: Inactive")
            return
        self.generation += 1
        self.logger.info(f"Page {self.__class__.__name__} refresh (gen={self.generation})")

    def cancel_pending_work(self):
        """Cancel workers belonging to this page."""
        # This is now mostly handled by WorkerManager tracking the owner and _active flag,
        # but subclasses can explicitly cancel named workers if needed.
        pass

    def destroy(self):
        """Properly clean up the page."""
        self.on_leave()
        self.deleteLater()
