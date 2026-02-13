#!/usr/bin/env python3
"""
Script to delete a single rosbag from the database and filesystem.

This will:
1. Find the rosbag by ID or filename
2. Delete its directory from disk
3. Remove its entry from the database

Usage:
    python3 delete_rosbag.py <rosbag_id>
    python3 delete_rosbag.py --name <filename>
    python3 delete_rosbag.py --list
"""

import asyncio
import argparse
import sys
import os

# When running this script directly, we need to set up the import path properly
# The script is at: backend/src/database/delete_rosbag.py
# database.py uses relative imports (from ..config), so we need to run as a module
# or add the path in a way that makes the imports work.
#
# Solution: Add the backend/src directory to the path, then import using absolute imports
# by treating src as the package root.
script_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.dirname(script_dir)  # backend/src/
backend_dir = os.path.dirname(src_dir)  # backend/

# Add backend/ to path so we can import src.*
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

# Now import using the package structure
from src.database.database import (
    get_rosbag_by_id,
    get_rosbag_by_filename,
    get_all_rosbags,
    delete_rosbag
)


def print_rosbag_info(rosbag):
    """Print formatted info about a rosbag."""
    print(f"  ID: {rosbag.id}")
    print(f"  Filename: {rosbag.filename}")
    print(f"  Directory: {rosbag.directory_path}")
    print(f"  State: {rosbag.state}")
    print(f"  Size: {rosbag.total_size / (1024*1024):.2f} MB")
    print(f"  Upload time: {rosbag.upload_time}")


async def list_rosbags():
    """List all rosbags in the database."""
    rosbags = await get_all_rosbags()
    
    if not rosbags:
        print("No rosbags found in database.")
        return
    
    print(f"\nFound {len(rosbags)} rosbag(s):\n")
    print("-" * 80)
    
    for rosbag in rosbags:
        print(f"ID: {rosbag.id:4} | {rosbag.filename[:50]:50} | State: {rosbag.state:10} | Size: {rosbag.total_size / (1024*1024):6.1f} MB")
    
    print("-" * 80)
    print(f"\nUse: python3 delete_rosbag.py <id>  to delete a specific rosbag")


async def delete_by_id(rosbag_id: int, force: bool = False):
    """Delete a rosbag by its ID."""
    rosbag = await get_rosbag_by_id(rosbag_id)
    
    if not rosbag:
        print(f"\n❌ Error: Rosbag with ID {rosbag_id} not found.")
        print("\nUse --list to see all available rosbags.")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("Delete Rosbag")
    print("=" * 60)
    
    print("\nFound rosbag:")
    print_rosbag_info(rosbag)
    
    if not force:
        print("\n⚠️  WARNING: This will permanently delete:")
        print(f"  - Database entry for ID {rosbag_id}")
        print(f"  - Directory: {rosbag.directory_path}")
        
        response = input("\nAre you sure? Type 'yes' to confirm: ").strip().lower()
        
        if response != 'yes':
            print("\n❌ Cancelled. Nothing was deleted.")
            sys.exit(0)
    
    print("\n🗑️  Deleting...")
    
    success = await delete_rosbag(rosbag_id)
    
    if success:
        print(f"  ✓ Deleted rosbag ID {rosbag_id} from database")
        print(f"  ✓ Removed directory: {rosbag.directory_path}")
        print("\n✅ Rosbag deleted successfully!")
    else:
        print(f"\n❌ Error: Failed to delete rosbag ID {rosbag_id}")
        sys.exit(1)


async def delete_by_name(filename: str, force: bool = False):
    """Delete a rosbag by its filename."""
    rosbag = await get_rosbag_by_filename(filename)
    
    if not rosbag:
        print(f"\n❌ Error: Rosbag with filename '{filename}' not found.")
        print("\nUse --list to see all available rosbags.")
        sys.exit(1)
    
    if rosbag.id is None:
        print(f"\n❌ Error: Rosbag '{filename}' has no ID.")
        sys.exit(1)
    
    await delete_by_id(rosbag.id, force)


def main():
    parser = argparse.ArgumentParser(
        description="Delete a single rosbag from the database and filesystem.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 delete_rosbag.py 42              Delete rosbag with ID 42
  python3 delete_rosbag.py --name mybag    Delete rosbag named 'mybag'
  python3 delete_rosbag.py 42 --force      Delete without confirmation
  python3 delete_rosbag.py --list          List all rosbags
        """
    )
    
    parser.add_argument(
        'rosbag_id',
        nargs='?',
        type=int,
        help='The ID of the rosbag to delete'
    )
    
    parser.add_argument(
        '--name',
        type=str,
        help='Delete by filename instead of ID'
    )
    
    parser.add_argument(
        '--list', '-l',
        action='store_true',
        help='List all rosbags and exit'
    )
    
    parser.add_argument(
        '--force', '-f',
        action='store_true',
        help='Skip confirmation prompt'
    )
    
    args = parser.parse_args()
    
    if args.list:
        asyncio.run(list_rosbags())
        return
    
    if args.name:
        asyncio.run(delete_by_name(args.name, args.force))
    elif args.rosbag_id:
        asyncio.run(delete_by_id(args.rosbag_id, args.force))
    else:
        parser.print_help()
        print("\n❌ Error: Please provide either a rosbag ID, --name, or --list")
        sys.exit(1)


if __name__ == "__main__":
    main()
