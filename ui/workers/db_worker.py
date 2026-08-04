from PySide6.QtCore import QRunnable, Signal, QObject
import traceback
import logging

class WorkerSignals(QObject):
    """
    Defines the signals available from a running worker thread.
    """
    finished = Signal(object)
    error = Signal(str)

class DatabaseWorker(QRunnable):
    """
    A generic worker for executing repository methods 
    using QThreadPool to avoid thread churn.
    """
    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        self.canceled = False
        self.job_info = None

    def __del__(self):
        job_name = self.job_info['name'] if self.job_info else f"DatabaseWorker-{id(self)}"
        # logging.getLogger("DatabaseWorker").debug(f"DESTROYED {job_name}")

    def run(self):
        if self.canceled:
            return
            
        try:
            result = self.fn(*self.args, **self.kwargs)
            if not self.canceled:
                self.signals.finished.emit(result)
        except Exception as e:
            if not self.canceled:
                # traceback.print_exc()
                self.signals.error.emit(str(e))
