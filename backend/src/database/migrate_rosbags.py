"""
Migration script to reorganize existing rosbags into hierarchical structure.

This script:
1. Backs up the current database
2. Reads all existing rosbags
3. Parses their dates and missions
4. Moves them to hierarchical structure: year/car/mission/rosbag_name
5. Updates database paths and metadata
6. Validates migration success

Usage:
    python3 migrate_rosbags.py [--dry-run]

Options:
    --dry-run    Show what would be migrated without actually moving files
"""

import asyncio
import aiosqlite
import os
import shutil
import json
from datetime import datetime
from typing import List, Dict, Optional
import sys

from .models import RosbagMetadata
from .metadata import get_rosbag_metadata, parse_rosbag_date_to_datetime
from ..config import (
    DATABASE_PATH,
    ROSBAG_STORAGE_DIR,
    BACKUP_DB_PATH,
    BACKUP_JSON_PATH
)



def create_database_backup():
    """Create backup of database file."""
    if os.path.exists(DATABASE_PATH):
        shutil.copy2(DATABASE_PATH, BACKUP_DB_PATH)
        print(f"✓ Database backed up to: {BACKUP_DB_PATH}")
    else:
        print(f"⚠️  No database found at {DATABASE_PATH}")


async def get_all_rosbags_from_db() -> List[RosbagMetadata]:
    """Fetch all rosbags from database."""
    rosbags = []

    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM rosbags ORDER BY id")
        rows = await cursor.fetchall()

        for row in rows:
            rosbags.append(RosbagMetadata(**dict(row)))

    return rosbags


def create_backup_manifest(rosbags: List[RosbagMetadata]):
    """Create JSON backup of all rosbag metadata."""
    manifest = {
        "backup_time": datetime.now().isoformat(),
        "total_rosbags": len(rosbags),
        "rosbags": []
    }

    for rosbag in rosbags:
        manifest["rosbags"].append({
            "id": rosbag.id,
            "filename": rosbag.filename,
            "current_path": rosbag.directory_path,
            "upload_time": rosbag.upload_time,
            "rosbag_date": rosbag.rosbag_date,
            "mission_type": rosbag.mission_type,
        })

    with open(BACKUP_JSON_PATH, 'w') as f:
        json.dump(manifest, f, indent=2)

    print(f"✓ Backup manifest created: {BACKUP_JSON_PATH}")


def calculate_new_path(rosbag: RosbagMetadata, storage_dir: str) -> Optional[str]:
    """
    Calculate new hierarchical path for a rosbag.

    Args:
        rosbag: RosbagMetadata object
        storage_dir: Base storage directory

    Returns:
        New path string, or None if cannot be categorized
    """
    # Get metadata using metadata.py
    metadata = get_rosbag_metadata(rosbag.rosbag_date, rosbag.mission_type)

    car = metadata['car']
    academic_year = metadata['academic_year']
    normalized_mission = metadata['normalized_mission']

    if not car or not academic_year or not normalized_mission:
        # Cannot categorize - put in uncategorized
        return os.path.join(storage_dir, "uncategorized", rosbag.filename)

    # Create hierarchical path
    return os.path.join(
        storage_dir,
        academic_year,
        car,
        normalized_mission,
        rosbag.filename
    )


async def migrate_single_rosbag(rosbag: RosbagMetadata, dry_run: bool = False) -> Dict:
    """
    Migrate a single rosbag to new structure.

    Args:
        rosbag: RosbagMetadata object
        dry_run: If True, don't actually move files

    Returns:
        Dict with migration results
    """
    result = {
        "id": rosbag.id,
        "filename": rosbag.filename,
        "old_path": rosbag.directory_path,
        "new_path": None,
        "success": False,
        "error": None,
        "skipped": False,
        "reason": None
    }

    # Check if old path exists
    if not os.path.exists(rosbag.directory_path):
        result["skipped"] = True
        result["reason"] = "Directory not found on disk"
        return result

    # Check if already in hierarchical structure (has at least 3 levels)
    path_parts = rosbag.directory_path.replace(f"{ROSBAG_STORAGE_DIR}/", "").split("/")
    if len(path_parts) >= 4:  # year/car/mission/rosbag_name
        result["skipped"] = True
        result["reason"] = "Already in hierarchical structure"
        return result

    # Calculate new path
    new_path = calculate_new_path(rosbag, ROSBAG_STORAGE_DIR)
    if not new_path:
        result["skipped"] = True
        result["reason"] = "Could not calculate new path"
        return result

    result["new_path"] = new_path

    # Check if new path already exists
    if os.path.exists(new_path):
        result["error"] = f"Target path already exists: {new_path}"
        return result

    if dry_run:
        result["success"] = True
        result["skipped"] = True
        result["reason"] = "Dry run - no files moved"
        return result

    # Actually perform migration
    try:
        # Create parent directories
        os.makedirs(os.path.dirname(new_path), exist_ok=True)

        # Move directory
        shutil.move(rosbag.directory_path, new_path)

        # Get metadata for database update
        metadata_dict = get_rosbag_metadata(rosbag.rosbag_date, rosbag.mission_type)

        # Update database
        async with aiosqlite.connect(DATABASE_PATH) as db:
            await db.execute("""
                UPDATE rosbags
                SET directory_path = ?, car = ?, academic_year = ?, mission_type = ?
                WHERE id = ?
            """, (
                new_path,
                metadata_dict['car'],
                metadata_dict['academic_year'],
                metadata_dict['normalized_mission'],
                rosbag.id
            ))
            await db.commit()

        result["success"] = True

    except Exception as e:
        result["error"] = str(e)

    return result


async def migrate_all_rosbags(dry_run: bool = False):
    """
    Main migration function.

    Args:
        dry_run: If True, don't actually move files or update database
    """
    print("=" * 70)
    print("ROSBAG MIGRATION SCRIPT")
    print("=" * 70)
    print()

    if dry_run:
        print("🔍 DRY RUN MODE - No files will be moved\n")
    else:
        print("⚠️  LIVE MODE - Files will be moved\n")

    # Step 1: Create backups
    if not dry_run:
        print("Step 1: Creating backups...")
        create_database_backup()
    else:
        print("Step 1: Skipping backups (dry run)\n")

    # Step 2: Load all rosbags
    print("Step 2: Loading rosbags from database...")
    rosbags = await get_all_rosbags_from_db()
    print(f"✓ Found {len(rosbags)} rosbags\n")

    if not dry_run:
        create_backup_manifest(rosbags)
        print()

    # Step 3: Migrate each rosbag
    print("Step 3: Migrating rosbags...\n")

    results = {
        "total": len(rosbags),
        "migrated": 0,
        "skipped": 0,
        "failed": 0,
        "details": []
    }

    for i, rosbag in enumerate(rosbags, 1):
        print(f"[{i}/{len(rosbags)}] Processing: {rosbag.filename}")

        result = await migrate_single_rosbag(rosbag, dry_run=dry_run)
        results["details"].append(result)

        if result["success"] and not result["skipped"]:
            results["migrated"] += 1
            print(f"  ✓ Migrated to: {result['new_path']}")
        elif result["skipped"]:
            results["skipped"] += 1
            print(f"  ⊘ Skipped: {result['reason']}")
        else:
            results["failed"] += 1
            print(f"  ✗ Failed: {result['error']}")

        print()

    # Step 4: Summary
    print("=" * 70)
    print("MIGRATION SUMMARY")
    print("=" * 70)
    print(f"Total rosbags:    {results['total']}")
    print(f"Migrated:         {results['migrated']}")
    print(f"Skipped:          {results['skipped']}")
    print(f"Failed:           {results['failed']}")
    print()

    if results["failed"] > 0:
        print("Failed migrations:")
        for detail in results["details"]:
            if detail["error"]:
                print(f"  - {detail['filename']}: {detail['error']}")
        print()

    if dry_run:
        print("🔍 This was a dry run. Run without --dry-run to perform migration.")
    elif results["failed"] == 0:
        print("✓ Migration completed successfully!")
        print(f"\nBackups saved:")
        print(f"  - Database: {BACKUP_DB_PATH}")
        print(f"  - Manifest: {BACKUP_JSON_PATH}")
    else:
        print("⚠️  Migration completed with errors.")
        print(f"   Database backup available at: {BACKUP_DB_PATH}")

    print()


async def restore_from_backup():
    """Restore database from backup (emergency rollback)."""
    if not os.path.exists(BACKUP_DB_PATH):
        print(f"✗ No backup found at {BACKUP_DB_PATH}")
        return

    print("⚠️  This will restore the database from backup.")
    print(f"   Current database will be overwritten.")
    print()

    response = input("Are you sure you want to restore? (yes/no): ")
    if response.lower() != "yes":
        print("Restore cancelled.")
        return

    shutil.copy2(BACKUP_DB_PATH, DATABASE_PATH)
    print(f"✓ Database restored from {BACKUP_DB_PATH}")


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Migrate rosbags to hierarchical structure")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be migrated without moving files")
    parser.add_argument("--restore", action="store_true", help="Restore database from backup")

    args = parser.parse_args()

    if args.restore:
        asyncio.run(restore_from_backup())
    else:
        asyncio.run(migrate_all_rosbags(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
