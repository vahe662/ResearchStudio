import os
import sys
import logging
import time
import faulthandler

faulthandler.enable()

from services.logging_service import LoggingService
from config import DEBUG

# Configure Logging
LoggingService.setup_logging(developer_mode=DEBUG)
logger = logging.getLogger("main")

# Always search this project first
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.database import create_database
from PySide6.QtWidgets import QApplication

def main():
    start_time = time.perf_counter()
    logger.info("Startup")
    
    app = QApplication(sys.argv)
    
    from ui.instrumentation import Instrumentation, start_instrumentation
    Instrumentation.DEVELOPER_MODE = DEBUG
    start_instrumentation()
    
    # Global Exception Handler
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        import traceback
        tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
        logger.error("Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback))

        # Write traceback to file
        crash_file = "debug/crash_traceback.txt" if os.path.exists("debug") else "crash_traceback.txt"
        try:
            with open(crash_file, "w") as f:
                f.write(tb_str)
        except Exception as e:
            logger.error(f"Failed to write crash traceback: {e}")

        from PySide6.QtWidgets import QMessageBox
        error_msg = (
            f"Exception Type: {exc_type.__name__}\n"
            f"Message: {exc_value}\n\n"
            f"Traceback:\n{tb_str}"
        )
        QMessageBox.critical(None, "Critical Error", error_msg)
        sys.exit(1)

    sys.excepthook = handle_exception
    
    from ui.splash_screen import ResearchStudioSplash
    splash = ResearchStudioSplash()
    splash.show()
    app.processEvents()
    splash.set_stage("Loading Database…", 15)
    
    db_start = time.perf_counter()
    create_database()
    logger.info(f"Database ({ (time.perf_counter() - db_start) * 1000:.2f} ms)")
    
    # Initialize Scraper Monitor Logging
    from ui.utils import QtLoggingHandler
    qt_handler = QtLoggingHandler()
    logging.getLogger().addHandler(qt_handler)
    
    app.processEvents()
    splash.set_stage("Loading Settings…", 35)
    app.processEvents()
    splash.set_stage("Loading Suppliers and Parsers…", 55)
    app.processEvents()
    splash.set_stage("Loading AI and Plugins…", 75)
    
    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()
    splash.set_stage("Ready.", 100)
    app.processEvents()
    splash.finish(window)

    logger.info(f"Finished ({ (time.perf_counter() - start_time) * 1000:.2f} ms)")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
