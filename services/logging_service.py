"""Logging utilities for Etsy Research Studio."""

import logging
import logging.handlers


class LoggingService:
    """Centralized logging configuration and helper methods."""

    @staticmethod
    def setup_logging(developer_mode: bool = False) -> None:
        """Configure application logging."""
        log_file = "research_studio.log"
        max_bytes = 10 * 1024 * 1024  # 10 MB
        backup_count = 5
        level = logging.DEBUG if developer_mode else logging.INFO
        if developer_mode:
            log_format = ("%(asctime)s [%(levelname)s] %(name)s "
                          "(%(threadName)s): %(message)s")
        else:
            log_format = "%(asctime)s [%(levelname)s]: %(message)s"
        formatter = logging.Formatter(log_format)
        file_handler = logging.handlers.RotatingFileHandler(log_file,maxBytes=max_bytes,backupCount=backup_count)
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        console_handler=logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(level)
        root_logger=logging.getLogger()
        root_logger.setLevel(level)
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
        mode='DEVELOPER' if developer_mode else 'PRODUCTION'
        logging.getLogger('main').info('Logging initialized in %s mode.',mode)

    @staticmethod
    def log_timing(name:str,duration_ms:float)->None:
        logging.getLogger('Timing').debug('TIMING: %s took %.2f ms',name,duration_ms)

    @staticmethod
    def log_resource_usage(qobjects:int,threads:int)->None:
        logging.getLogger('Resources').debug('RESOURCES: QObjects=%d, Threads=%d',qobjects,threads)
