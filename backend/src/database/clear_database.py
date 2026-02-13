#!/usr/bin/env python3
"""
Script to clear the database and uploaded rosbags.

This will:
1. Truncate the rosbags table (safe while server is running)
2. Clear all uploaded rosbag files (keeps directory for bind mounts)
3. Clear build cache (keeps directory for bind mounts)
4. Allow you to start fresh without restarting the server
"""

import os
import shutil
import sqlite3
import sys

from ..config import (
    DATABASE_PATH,
    ROSBAG_STORAGE_DIR,
    CACHE_FILE,
    BUILD_CACHE_PATH
)


def clear_directory(dir_path):
    """Remove all contents of a directory without removing the directory itself.
    Safe for Docker bind mount points.
    """
    for entry in os.listdir(dir_path):
        entry_path = os.path.join(dir_path, entry)
        if os.path.isdir(entry_path):
            shutil.rmtree(entry_path)
        else:
            os.remove(entry_path)


def main():
    print("=" * 60)
    print("Clear Database & Rosbags")
    print("=" * 60)

    # Check what exists
    db_exists = os.path.exists(DATABASE_PATH)
    storage_exists = os.path.exists(ROSBAG_STORAGE_DIR)
    cache_exists = os.path.exists(CACHE_FILE)
    build_cache_exists = os.path.exists(BUILD_CACHE_PATH)

    print("\nCurrent state:")
    print(f"  Database ({DATABASE_PATH}): {'EXISTS' if db_exists else 'NOT FOUND'}")
    if db_exists:
        size_kb = os.path.getsize(DATABASE_PATH) / 1024
        print(f"    Size: {size_kb:.1f} KB")
        try:
            conn = sqlite3.connect(DATABASE_PATH)
            cursor = conn.execute("SELECT COUNT(*) FROM rosbags")
            count = cursor.fetchone()[0]
            conn.close()
            print(f"    Rosbags: {count}")
        except sqlite3.Error:
            print("    Rosbags: (table not found)")

    print(f"  Storage ({ROSBAG_STORAGE_DIR}): {'EXISTS' if storage_exists else 'NOT FOUND'}")
    if storage_exists:
        total_size = sum(
            os.path.getsize(os.path.join(root, file))
            for root, dirs, files in os.walk(ROSBAG_STORAGE_DIR)
            for file in files
        )
        size_mb = total_size / (1024 * 1024)
        file_count = sum(len(files) for _, _, files in os.walk(ROSBAG_STORAGE_DIR))
        print(f"    Size: {size_mb:.1f} MB")
        print(f"    Files: {file_count}")

    print(f"  Cache ({CACHE_FILE}): {'EXISTS' if cache_exists else 'NOT FOUND'}")

    print(f"  Build cache ({BUILD_CACHE_PATH}): {'EXISTS' if build_cache_exists else 'NOT FOUND'}")
    if build_cache_exists:
        bc_size = sum(
            os.path.getsize(os.path.join(root, file))
            for root, dirs, files in os.walk(BUILD_CACHE_PATH)
            for file in files
        )
        bc_mb = bc_size / (1024 * 1024)
        print(f"    Size: {bc_mb:.1f} MB")

    if not db_exists and not storage_exists and not cache_exists and not build_cache_exists:
        print("\n✓ Already clean! Nothing to delete.")
        return

    # Confirm
    print("\n⚠️  WARNING: This will permanently delete:")
    if db_exists:
        print(f"  - All rows in {DATABASE_PATH} (rosbag metadata)")
    if storage_exists:
        print(f"  - {ROSBAG_STORAGE_DIR}/ contents (all uploaded rosbag files)")
    if cache_exists:
        print(f"  - {CACHE_FILE} (git pull cache)")
    if build_cache_exists:
        print(f"  - {BUILD_CACHE_PATH}/ contents (build cache: sbg_driver + turtle_interfaces)")

    response = input("\nAre you sure? Type 'yes' to confirm: ").strip().lower()

    if response != 'yes':
        print("\n❌ Cancelled. Nothing was deleted.")
        sys.exit(0)

    # Delete
    print("\n🧹 Cleaning up...")

    if db_exists:
        try:
            conn = sqlite3.connect(DATABASE_PATH)
            conn.execute("DELETE FROM rosbags")
            conn.execute("VACUUM")
            conn.commit()
            conn.close()
            print(f"  ✓ Truncated rosbags table in {DATABASE_PATH}")
        except sqlite3.Error as e:
            print(f"  ⚠️  DB truncate failed ({e}), deleting file instead")
            os.remove(DATABASE_PATH)
            print(f"  ✓ Deleted {DATABASE_PATH}")

    if storage_exists:
        clear_directory(ROSBAG_STORAGE_DIR)
        print(f"  ✓ Cleared {ROSBAG_STORAGE_DIR}/")

    if cache_exists:
        os.remove(CACHE_FILE)
        print(f"  ✓ Deleted {CACHE_FILE}")

    if build_cache_exists:
        clear_directory(BUILD_CACHE_PATH)
        print(f"  ✓ Cleared {BUILD_CACHE_PATH}/")

    print("\n✅ Database, rosbags, and build cache cleared successfully!")
    print("The server does not need to be restarted.")

if __name__ == "__main__":
    main()
