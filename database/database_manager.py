import sqlite3
import shutil
import os
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self, db_path):
        self.db_path = db_path
        self.backup_dir = "BACKUP"
        os.makedirs(self.backup_dir, exist_ok=True)

    def backup(self):
        """Create a timestamped backup of the database."""
        if not os.path.exists(self.db_path):
            logger.warning(f"Cannot backup: {self.db_path} does not exist.")
            return None
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(self.backup_dir, f"etsy_backup_{timestamp}.db")
        try:
            shutil.copy2(self.db_path, backup_path)
            logger.info(f"Database backed up to {backup_path}")
            return backup_path
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            return None

    def restore(self, backup_path):
        """Restore database from a backup file."""
        if not os.path.exists(backup_path):
            logger.error(f"Restore failed: {backup_path} does not exist.")
            return False
            
        try:
            # First backup current state before restoring
            self.backup()
            shutil.copy2(backup_path, self.db_path)
            logger.info(f"Database restored from {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Restore failed: {e}")
            return False

    def check_integrity(self):
        """Run PRAGMA integrity_check."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("PRAGMA integrity_check")
            result = cursor.fetchone()[0]
            conn.close()
            
            if result == "ok":
                logger.info("Database integrity check passed.")
                return True
            else:
                logger.error(f"Database integrity check failed: {result}")
                return False
        except Exception as e:
            logger.error(f"Integrity check error: {e}")
            return False

    def verify_indexes(self):
        """Verify that all expected indexes exist."""
        expected_indexes = [
            "idx_listings_shop", "idx_listings_normalized_shop", "idx_listings_category", 
            "idx_listings_price", "idx_listings_rating", "idx_listings_last_updated"
        ]
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
            existing_indexes = [row[0] for row in cursor.fetchall()]
            conn.close()
            
            missing = [idx for idx in expected_indexes if idx not in existing_indexes]
            if missing:
                logger.warning(f"Missing indexes: {missing}")
                return False, missing
            
            logger.info("All essential indexes verified.")
            return True, []
        except Exception as e:
            logger.error(f"Index verification error: {e}")
            return False, []

    def verify_transaction_rollback(self):
        """Test if transactions can correctly rollback."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Start transaction
            cursor.execute("BEGIN TRANSACTION")
            # Try to insert something that should be rolled back
            # We use a temporary table for safety
            cursor.execute("CREATE TEMP TABLE rollback_test (id INTEGER)")
            cursor.execute("INSERT INTO rollback_test VALUES (1)")
            
            # Verify data is there
            cursor.execute("SELECT COUNT(*) FROM rollback_test")
            if cursor.fetchone()[0] != 1:
                conn.close()
                return False
                
            # Rollback
            conn.rollback()
            
            # Verify table is gone (or empty if it survived rollback of BEGIN)
            # Actually, CREATE TEMP TABLE might not be fully roll-backable in terms of existence in some sqlite versions,
            # but the data definitely is.
            try:
                cursor.execute("SELECT COUNT(*) FROM rollback_test")
                count = cursor.fetchone()[0]
                if count != 0:
                    conn.close()
                    return False
            except sqlite3.OperationalError:
                # Table might be gone, which is also fine for rollback of CREATE
                pass
                
            conn.close()
            logger.info("Transaction rollback verification passed.")
            return True
        except Exception as e:
            logger.error(f"Transaction rollback verification error: {e}")
            return False
