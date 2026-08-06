"""
Main entry point for Etsy Research Studio.

Initializes logging, the database, splash screen,
global exception handling, and the main application window.
"""

import faulthandler
import logging
import os
import sys
import time
import traceback

from PySide6.QtWidgets import QApplication

from config import DEBUG
from database.database import create_database
from services.logging_service import LoggingService

faulthandler.enable()

LoggingService.setup_logging(developer_mode=DEBUG)
logger = logging.getLogger("main")

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def main():
    """Start the Etsy Research Studio application."""
    start_time = time.perf_counter()
    logger.info("Startup")

    app = QApplication(sys.argv)

    # Delayed imports are intentional.
    from PySide6.QtWidgets import QMessageBox

    from ui.instrumentation import Instrumentation, start_instrumentation
    from ui.main_window import MainWindow
    from ui.splash_screen import ResearchStudioSplash
    from ui.utils import QtLoggingHandler

    Instrumentation.DEVELOPER_MODE = DEBUG
    start_instrumentation()

    def handle_exception(exc_type, exc_value, exc_traceback):
        """Global exception handler."""
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return

        tb_str = "".join(
            traceback.format_exception(exc_type, exc_value, exc_traceback)
        )
        logger.error(
            "Uncaught exception",
            exc_info=(exc_type, exc_value, exc_traceback),
        )

        crash_file = (
            "debug/crash_traceback.txt"
            if os.path.exists("debug")
            else "crash_traceback.txt"
        )

        try:
            with open(crash_file, "w", encoding="utf-8") as f:
                f.write(tb_str)
        except OSError as exc:
            logger.error("Failed to write crash traceback: %s", exc)

        error_msg = (
            f"Exception Type: {exc_type.__name__}\n"
            f"Message: {exc_value}\n\n"
            f"Traceback:\n{tb_str}"
        )
        QMessageBox.critical(None, "Critical Error", error_msg)
        sys.exit(1)

    sys.excepthook = handle_exception

    splash = ResearchStudioSplash()
    splash.show()
    app.processEvents()

    splash.set_stage("Loading Database…", 15)

    db_start = time.perf_counter()
    create_database()
    logger.info(
        "Database (%.2f ms)",
        (time.perf_counter() - db_start) * 1000,
    )

    qt_handler = QtLoggingHandler()
    logging.getLogger().addHandler(qt_handler)

    app.processEvents()
    splash.set_stage("Loading Settings…", 35)
    app.processEvents()
    splash.set_stage("Loading Suppliers and Parsers…", 55)
    app.processEvents()
    splash.set_stage("Loading AI and Plugins…", 75)

    window = MainWindow()
    window.show()
    splash.set_stage("Ready.", 100)
    app.processEvents()
    splash.finish(window)

    logger.info(
        "Finished (%.2f ms)",
        (time.perf_counter() - start_time) * 1000,
    )
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
