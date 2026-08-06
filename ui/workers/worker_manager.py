import logging
import time

from PySide6.QtCore import QMutex, QMutexLocker, QObject, QThreadPool

from ui.instrumentation import Instrumentation
from ui.workers.db_worker import DatabaseWorker

LOGGER = logging.getLogger(__name__)

class WorkerManager(QObject):
    _instance = None
    
    def __init__(self):
        super().__init__()
        self.thread_pool = QThreadPool.globalInstance()
        # Limit to reasonable number of background tasks to avoid overwhelming the DB
        self.thread_pool.setMaxThreadCount(max(4, self.thread_pool.maxThreadCount()))
        self.active_jobs = {} # task_name -> worker
        self.mutex = QMutex()
        self.worker_counter = 0
        
        # Timeout Detection
        from PySide6.QtCore import QTimer
        self.timeout_timer = QTimer(self)
        self.timeout_timer.setInterval(30000) # Check every 30s
        self.timeout_timer.timeout.connect(self._check_timeouts)
        self.timeout_timer.start()

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = WorkerManager()
        return cls._instance

    @Instrumentation.trace
    def submit(self, fn, *args, name=None, owner=None, generation=None, callback=None, error_callback=None, **kwargs):
        """
        Submit a function to be executed in a background worker using QThreadPool.
        Returns a task_name.
        """
        with QMutexLocker(self.mutex):
            self.worker_counter += 1
            worker_id = self.worker_counter
            task_name = name or f"Worker-{worker_id}"
            
            from ui.debug.debug_manager import DebugManager
            debug = DebugManager.instance()
            # Try to extract listing_id from kwargs if present
            lid = kwargs.get('listing_id') or (args[0].listing_id if args and hasattr(args[0], 'listing_id') else None)
            debug.worker().register_worker(task_name, task=str(fn), listing_id=lid)
            debug.worker().worker_started(task_name)
            
            job = {
                'id': worker_id,
                'name': task_name,
                'fn': fn,
                'args': args,
                'kwargs': kwargs,
                'owner': owner,
                'generation': generation,
                'callback': callback,
                'error_callback': error_callback,
                'created_at': time.perf_counter()
            }
        
            LOGGER.info(f"CREATE {task_name} (owner={type(owner).__name__ if owner else 'None'}, gen={generation})")
            
            worker = DatabaseWorker(fn, *args, **kwargs)
            worker.job_info = job
            worker.start_time = time.perf_counter()
            
            self.active_jobs[task_name] = worker
            
            # Connect signals
            worker.signals.finished.connect(lambda result: self._on_worker_finished(task_name, result))
            worker.signals.error.connect(lambda err: self._on_worker_error(task_name, err))
            
            self.thread_pool.start(worker)
            return task_name

    def is_running(self, name):
        """Check if a job with the given name is currently active."""
        if not name:
            return False
        with QMutexLocker(self.mutex):
            return name in self.active_jobs

    @Instrumentation.trace
    def cancel(self, name):
        """Cancel a job by name. Marks worker as canceled."""
        if not name:
            return
        with QMutexLocker(self.mutex):
            worker = self.active_jobs.get(name)
            if worker:
                LOGGER.info(f"CANCEL {name} (active worker marked as canceled)")
                worker.canceled = True

    @Instrumentation.trace
    def cancel_all(self):
        """Cancel all active jobs."""
        with QMutexLocker(self.mutex):
            LOGGER.info(f"CANCEL ALL ({len(self.active_jobs)} active jobs)")
            for worker in self.active_jobs.values():
                worker.canceled = True

    def _on_worker_finished(self, task_name, result):
        worker = None
        with QMutexLocker(self.mutex):
            worker = self.active_jobs.pop(task_name, None)
            
        if not worker:
            return

        job = worker.job_info
        duration = (time.perf_counter() - worker.start_time) * 1000

        if not self._is_job_valid(job, worker):
            LOGGER.info(f"STALE CALLBACK IGNORED: {job['name']}")
            return

        LOGGER.info(f"END {job['name']} ({duration:.2f} ms)")
        
        if job['callback']:
            try:
                from ui.debug.debug_manager import DebugManager
                DebugManager.instance().worker().worker_finished(job['name'])
                job['callback'](result)
            except Exception as e:
                LOGGER.error(f"Error in callback for {job['name']}: {e}")

    def _on_worker_error(self, task_name, error):
        worker = None
        with QMutexLocker(self.mutex):
            worker = self.active_jobs.pop(task_name, None)
            
        if not worker:
            return

        job = worker.job_info

        if not self._is_job_valid(job, worker):
            LOGGER.info(f"STALE CALLBACK IGNORED (Error): {job['name']} - {error}")
            return

        LOGGER.error(f"ERROR {job['name']}: {error}")
        
        from ui.debug.debug_manager import DebugManager
        DebugManager.instance().worker().worker_failed(job['name'], error=str(error))
        
        if job['error_callback']:
            try:
                job['error_callback'](error)
            except Exception as e:
                LOGGER.error(f"Error in error_callback for {job['name']}: {e}")

    def _check_timeouts(self):
        """Detect and log long-running workers."""
        now = time.perf_counter()
        with QMutexLocker(self.mutex):
            for task_name, worker in self.active_jobs.items():
                duration = now - worker.start_time
                if duration > 300: # 5 minutes
                    LOGGER.warning(f"TIMEOUT DETECTED: {task_name} has been running for {duration:.2f}s")

    def _is_job_valid(self, job, worker):
        if getattr(worker, 'canceled', False):
            return False
            
        owner = job.get('owner')
        generation = job.get('generation')
        job_name = job.get('name', 'Unknown')
        
        if owner:
            # 1. Check if owner is still alive (not deleted)
            try:
                if hasattr(owner, 'parent'):
                    _ = owner.parent()
            except RuntimeError:
                LOGGER.info(f"VALIDATION FAILED: {job_name} - Owner C++ object deleted")
                return False
                
            # 2. Check generation match
            if generation is not None and hasattr(owner, 'generation'):
                if owner.generation != generation:
                    LOGGER.info(f"VALIDATION FAILED: {job_name} - Generation mismatch (job={generation}, owner={owner.generation})")
                    return False
        
        return True
