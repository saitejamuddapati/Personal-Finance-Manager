"""
AI Personal Finance Manager - Logging Utilities
"""

import logging
import logging.handlers
import os
from pathlib import Path
from typing import Optional


def get_logger(
    name: str,
    level: str = "INFO",
    log_file: Optional[str] = None,
    max_file_size_mb: int = 10,
    backup_count: int = 5,
    format_string: Optional[str] = None
) -> logging.Logger:
    """
    Get configured logger instance
    
    Args:
        name: Logger name
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_file: Path to log file (optional)
        max_file_size_mb: Maximum log file size in MB
        backup_count: Number of backup files to keep
        format_string: Custom format string
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    # Set level
    level_map = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    logger.setLevel(level_map.get(level.upper(), logging.INFO))
    
    # Remove existing handlers
    logger.handlers = []
    
    # Default format
    if format_string is None:
        format_string = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    formatter = logging.Formatter(format_string)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler (skip on read-only serverless filesystems like Vercel)
    if log_file and not (os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")):
        try:
            log_dir = os.path.dirname(log_file)
            if log_dir:
                Path(log_dir).mkdir(parents=True, exist_ok=True)

            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=max_file_size_mb * 1024 * 1024,
                backupCount=backup_count
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except OSError:
            pass
    
    return logger


class AuditLogger:
    """Specialized logger for audit events"""
    
    def __init__(self, log_file: str = "logs/audit.log"):
        self.logger = get_logger(
            name="audit",
            level="INFO",
            log_file=log_file,
            format_string='%(asctime)s - AUDIT - %(message)s'
        )
    
    def log_event(self, event_type: str, details: dict):
        """Log an audit event"""
        self.logger.info(f"{event_type} - {details}")
    
    def file_uploaded(self, file_hash: str, filename: str, user_id: str):
        """Log file upload event"""
        self.log_event("FILE_UPLOADED", {
            'file_hash': file_hash,
            'filename': filename,
            'user_id': user_id
        })
    
    def transactions_imported(self, upload_id: str, count: int, user_id: str):
        """Log transactions import event"""
        self.log_event("TRANSACTIONS_IMPORTED", {
            'upload_id': upload_id,
            'count': count,
            'user_id': user_id
        })
    
    def category_updated(self, transaction_hash: str, old_category: str, new_category: str, user_id: str):
        """Log category update event"""
        self.log_event("CATEGORY_UPDATED", {
            'transaction_hash': transaction_hash,
            'old_category': old_category,
            'new_category': new_category,
            'user_id': user_id
        })
    
    def budget_created(self, budget_id: str, category: str, amount: float, user_id: str):
        """Log budget creation event"""
        self.log_event("BUDGET_CREATED", {
            'budget_id': budget_id,
            'category': category,
            'amount': amount,
            'user_id': user_id
        })
    
    def analysis_run(self, analysis_type: str, user_id: str, params: dict):
        """Log analysis run event"""
        self.log_event("ANALYSIS_RUN", {
            'analysis_type': analysis_type,
            'user_id': user_id,
            'params': params
        })


# Global audit logger instance
_audit_logger: Optional[AuditLogger] = None


def get_audit_logger(log_file: str = "logs/audit.log") -> AuditLogger:
    """Get or create global audit logger"""
    global _audit_logger
    if _audit_logger is None:
        _audit_logger = AuditLogger(log_file)
    return _audit_logger
