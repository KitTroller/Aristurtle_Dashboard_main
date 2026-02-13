"""
Processing logger for rosbag processing pipeline.

Writes structured log entries to a processing.log file in each rosbag's
directory. Also prints to stdout for console visibility.

Log granularity: Standard (operation-level events).
On reprocessing, the log file is deleted and rewritten fresh.
"""

import os
from datetime import datetime


class ProcessingLogger:
    """
    Logger that writes to processing.log in a rosbag directory.

    Each log line: [YYYY-MM-DD HH:MM:SS] [LEVEL] message

    Usage:
        logger = ProcessingLogger("/path/to/rosbag_dir")
        logger.info("Processing started")
        logger.warn("Skipped velocity_control: topics missing")
        logger.error("mcap convert failed: ...")
    """

    LOG_FILENAME = "processing.log"

    def __init__(self, rosbag_dir: str):
        self.rosbag_dir = rosbag_dir
        self.log_path = os.path.join(rosbag_dir, self.LOG_FILENAME)
        self._file = None

    def _ensure_open(self):
        """Open log file for writing (overwrites existing)."""
        if self._file is None:
            self._file = open(self.log_path, "w")

    def _write(self, level: str, message: str):
        """Write a log entry to file and stdout."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] [{level}] {message}"

        # Write to file
        self._ensure_open()
        self._file.write(line + "\n")
        self._file.flush()

        # Also print to stdout
        print(line)

    def info(self, message: str):
        self._write("INFO", message)

    def warn(self, message: str):
        self._write("WARN", message)

    def error(self, message: str):
        self._write("ERROR", message)

    def close(self):
        """Close the log file handle."""
        if self._file is not None:
            self._file.close()
            self._file = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
