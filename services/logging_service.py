import logging
import logging.handlers
import os

class LoggingService:
    @staticmethod
    def setup_logging(developer_mode=False):
        log_file = "research_studio.log"
        max_bytes = 10 * 1024 * 1024 # 10MB
        backup_count = 5
        
        # Determine Level
        level = logging.DEBUG if developer_mode else logging.INFO
        
        # Formatter
        if developer_mode:
            log_format = '%(asctime)s [%(levelname)s] %(name)s (%(threadName)s): %(message)s'
        else:
            log_format = '%(asctime)s [%(levelname)s]: %(message)s'
            
        formatter = logging.Formatter(log_format)
        
        # Handlers
        # Rotating File Handler
        file_handler = logging.handlers.RotatingFileHandler(
            log_file, maxBytes=max_bytes, backupCount=backup_count
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        
        # Console Handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(level)
        
        # Root Logger setup
        root_logger = logging.getLogger()
        root_logger.setLevel(level)
        
        # Remove existing handlers
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
        
        logging.getLogger("main").info(f"Logging initialized in {'DEVELOPER' if developer_mode else 'PRODUCTION'} mode.")

    @staticmethod
    def log_timing(name, duration_ms):
        logger = logging.getLogger("Timing")
        logger.debug(f"TIMING: {name} took {duration_ms:.2f} ms")

    @staticmethod
    def log_resource_usage(qobjects, threads):
        logger = logging.getLogger("Resources")
        logger.debug(f"RESOURCES: QObjects={qobjects}, Threads={threads}")
