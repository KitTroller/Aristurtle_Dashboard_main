#!/usr/bin/env python3
"""
Standalone CLI for rosbag reprocessing.

Operates directly on the database and filesystem without requiring
the FastAPI server to be running. After resetting state, runs
the processing pipeline inline.

Run from the project root (serverRosbag/):

  # Reprocess a single rosbag by its database ID
  python3 -m backend.reprocess_cli single 42

  # Reprocess a single rosbag and force-rebuild the build cache
  python3 -m backend.reprocess_cli single 42 --force-rebuild

  # Reprocess every rosbag recorded on a specific track date
  python3 -m backend.reprocess_cli track-date 2024-05-21

  # Reprocess ALL rosbags (regardless of state)
  python3 -m backend.reprocess_cli all

  # Reprocess all rosbags whose state is 'failed'
  python3 -m backend.reprocess_cli failed

  # Same as above but also force-rebuild build caches
  python3 -m backend.reprocess_cli failed --force-rebuild

  # Reprocess all ready rosbags that HAVE odom.mat
  python3 -m backend.reprocess_cli with-mat odom

  # Reprocess all ready rosbags missing odom OR map mat files
  python3 -m backend.reprocess_cli without-mat odom map

  # Reprocess all ready rosbags missing any mat file, with forced rebuild
  python3 -m backend.reprocess_cli without-mat odom map velocity_control steering_control --force-rebuild

What each command does:
  1. Deletes generated files (.mcap, .mat, .log) from the rosbag directory
  2. Optionally clears the build cache for the rosbag's git commit (--force-rebuild)
  3. Resets the database state to 'pending'
  4. Runs the full processing pipeline inline (git checkout, build, mcap convert, analyzeRB)

Notes:
  - The server does NOT need to be running for CLI usage.
  - If the server IS running, the frontend will pick up state changes via polling.
  - Use --force-rebuild only when the build cache itself is suspected to be bad.
  - Track dates use YYYY-MM-DD format (e.g., 2025-10-13).
  - Valid mat types: odom, map, velocity_control, steering_control
  - with-mat uses AND logic: rosbags must have ALL specified mats.
  - without-mat uses OR logic: rosbags missing ANY of the specified mats.
  - Rosbag IDs can be found via: sqlite3 backend/rosbags.db "SELECT id, filename, state FROM rosbags"
"""

import argparse
import asyncio
import sys
import os

# Ensure backend package is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.src.database.database import init_database, VALID_MAT_TYPES
from backend.src.reprocess import (
    reprocess_single,
    reprocess_by_track_date,
    reprocess_all_failed,
    reprocess_all_rosbags,
    reprocess_by_mat_status,
)
from backend.src.processor.processor import process_all_pending


async def cmd_single(rosbag_id: int, force_rebuild: bool) -> None:
    """Reprocess a single rosbag by ID."""
    await init_database()

    print(f"Reprocessing rosbag ID {rosbag_id} (force_rebuild={force_rebuild})")
    print("-" * 60)

    try:
        result = await reprocess_single(rosbag_id, force_rebuild)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

    print_result(result)

    print("\nStarting processing pipeline...")
    print("=" * 60)
    await process_all_pending()
    print("=" * 60)
    print("Done.")


async def cmd_track_date(date_str: str, force_rebuild: bool) -> None:
    """Reprocess all rosbags on a specific track date."""
    await init_database()

    print(f"Reprocessing all rosbags for date {date_str} (force_rebuild={force_rebuild})")
    print("-" * 60)

    try:
        result = await reprocess_by_track_date(date_str, force_rebuild)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

    print_result(result)

    print("\nStarting processing pipeline...")
    print("=" * 60)
    await process_all_pending()
    print("=" * 60)
    print("Done.")


async def cmd_failed(force_rebuild: bool) -> None:
    """Reprocess all failed rosbags."""
    await init_database()

    print(f"Reprocessing all failed rosbags (force_rebuild={force_rebuild})")
    print("-" * 60)

    try:
        result = await reprocess_all_failed(force_rebuild)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

    print_result(result)

    print("\nStarting processing pipeline...")
    print("=" * 60)
    await process_all_pending()
    print("=" * 60)
    print("Done.")


async def cmd_all(force_rebuild: bool) -> None:
    """Reprocess ALL rosbags."""
    await init_database()

    print(f"Reprocessing ALL rosbags (force_rebuild={force_rebuild})")
    print("-" * 60)

    try:
        result = await reprocess_all_rosbags(force_rebuild)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

    print_result(result)

    print("\nStarting processing pipeline...")
    print("=" * 60)
    await process_all_pending()
    print("=" * 60)
    print("Done.")


async def cmd_mat_filter(mat_types: list, has_mat: bool, force_rebuild: bool) -> None:
    """Reprocess rosbags based on mat file availability."""
    await init_database()

    # Validate mat types
    invalid = [t for t in mat_types if t not in VALID_MAT_TYPES]
    if invalid:
        print(f"Error: Invalid mat type(s): {', '.join(invalid)}")
        print(f"Valid types: {', '.join(VALID_MAT_TYPES)}")
        sys.exit(1)

    direction = "with" if has_mat else "without"
    logic = "AND (all present)" if has_mat else "OR (any missing)"
    print(f"Reprocessing rosbags {direction} mat file(s): {', '.join(mat_types)} [{logic}]")
    print(f"force_rebuild={force_rebuild}")
    print("-" * 60)

    try:
        result = await reprocess_by_mat_status(mat_types, has_mat=has_mat, force_rebuild=force_rebuild)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

    print_result(result)

    print("\nStarting processing pipeline...")
    print("=" * 60)
    await process_all_pending()
    print("=" * 60)
    print("Done.")


def print_result(result: dict) -> None:
    """Print reprocessing result summary."""
    queued = result.get("queued", [])
    errors = result.get("errors", [])

    print(f"\nTotal: {result['total']}")
    print(f"Queued: {len(queued)}")
    print(f"Errors: {len(errors)}")

    if queued:
        print("\nQueued for reprocessing:")
        for item in queued:
            print(f"  ID {item['id']:>4d}  {item['filename']}")
            if item["deleted_files"]:
                print(f"          Cleaned: {', '.join(item['deleted_files'])}")

    if errors:
        print("\nErrors:")
        for err in errors:
            print(f"  ID {err['id']:>4d}  {err['filename']}: {err['error']}")


def main():
    parser = argparse.ArgumentParser(
        description="Rosbag reprocessing CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s all
  %(prog)s all --force-rebuild
  %(prog)s single 42
  %(prog)s single 42 --force-rebuild
  %(prog)s track-date 2024-05-21
  %(prog)s track-date 2025-10-13 --force-rebuild
  %(prog)s failed
  %(prog)s failed --force-rebuild
  %(prog)s with-mat odom
  %(prog)s with-mat odom map
  %(prog)s without-mat odom
  %(prog)s without-mat odom map velocity_control steering_control
  %(prog)s without-mat map --force-rebuild
        """,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # single
    sp_single = subparsers.add_parser("single", help="Reprocess a single rosbag by ID")
    sp_single.add_argument("rosbag_id", type=int, help="Rosbag database ID")
    sp_single.add_argument(
        "--force-rebuild", action="store_true",
        help="Force rebuild of build cache for this rosbag's commit",
    )

    # track-date
    sp_date = subparsers.add_parser("track-date", help="Reprocess all rosbags on a track date")
    sp_date.add_argument("date", type=str, help="Track date in YYYY-MM-DD format")
    sp_date.add_argument(
        "--force-rebuild", action="store_true",
        help="Force rebuild of build cache for affected commits",
    )

    # all
    sp_all = subparsers.add_parser("all", help="Reprocess ALL rosbags regardless of state")
    sp_all.add_argument(
        "--force-rebuild", action="store_true",
        help="Force rebuild of build cache for all commits",
    )

    # failed
    sp_failed = subparsers.add_parser("failed", help="Reprocess all failed rosbags")
    sp_failed.add_argument(
        "--force-rebuild", action="store_true",
        help="Force rebuild of build cache for affected commits",
    )

    # with-mat
    sp_with = subparsers.add_parser(
        "with-mat",
        help="Reprocess ready rosbags that HAVE specified mat file(s) (AND logic)",
    )
    sp_with.add_argument(
        "mat_types", nargs="+",
        choices=VALID_MAT_TYPES,
        help="Mat file type(s) to filter by",
    )
    sp_with.add_argument(
        "--force-rebuild", action="store_true",
        help="Force rebuild of build cache for affected commits",
    )

    # without-mat
    sp_without = subparsers.add_parser(
        "without-mat",
        help="Reprocess ready rosbags MISSING any specified mat file(s) (OR logic)",
    )
    sp_without.add_argument(
        "mat_types", nargs="+",
        choices=VALID_MAT_TYPES,
        help="Mat file type(s) to filter by",
    )
    sp_without.add_argument(
        "--force-rebuild", action="store_true",
        help="Force rebuild of build cache for affected commits",
    )

    args = parser.parse_args()

    if args.command == "all":
        asyncio.run(cmd_all(args.force_rebuild))
    elif args.command == "single":
        asyncio.run(cmd_single(args.rosbag_id, args.force_rebuild))
    elif args.command == "track-date":
        asyncio.run(cmd_track_date(args.date, args.force_rebuild))
    elif args.command == "failed":
        asyncio.run(cmd_failed(args.force_rebuild))
    elif args.command == "with-mat":
        asyncio.run(cmd_mat_filter(args.mat_types, has_mat=True, force_rebuild=args.force_rebuild))
    elif args.command == "without-mat":
        asyncio.run(cmd_mat_filter(args.mat_types, has_mat=False, force_rebuild=args.force_rebuild))


if __name__ == "__main__":
    main()
