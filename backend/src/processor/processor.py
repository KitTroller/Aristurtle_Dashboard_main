#!/usr/bin/env python3
"""
Rosbag processing module.

This module processes pending rosbags by:
1. Querying pending rosbags grouped by commit hash
2. Ensuring turtle_interfaces is built/cached for each commit
3. Running processing operations on each rosbag
4. Updating state in the database (frontend polls for changes)

Can be used as:
- Imported function: process_all_pending() for BackgroundTask integration
- Standalone script: python processor.py [--once] for testing/manual runs
"""

import asyncio
import argparse
import json
import os
import sys
from datetime import datetime
from typing import Optional

from ..database.database import (
    init_database,
    get_pending_rosbags_grouped_by_commit,
    update_rosbag_state,
    update_rosbag_finished_status,
    update_rosbag_failed,
    update_rosbag_mat_flags
)
from ..upload_operations.build_cache import ensure_build_cached, get_source_command
from .processor_operations import run_all_operations, get_finished_status
from .processor_logger import ProcessingLogger
from ..database.models import RosbagMetadata


# Processing interval in seconds (for standalone mode only)
DEFAULT_INTERVAL = 10


async def process_all_pending() -> dict:
    """
    One-shot function to process all pending rosbags.

    This is the main entry point for BackgroundTask integration.
    Call this from main.py after upload completes.

    Returns:
        Dict with processing results
    """
    log("=" * 60)
    log("Processing triggered (BackgroundTask)")
    log("=" * 60)

    try:
        results = await process_pending_rosbags()
        return results
    except Exception as e:
        log(f"Error in processing: {e}", "ERROR")
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}
    

async def process_pending_rosbags() -> dict:
    """
    Process all pending rosbags.

    Returns:
        Dict with overall processing results
    """
    # Get pending rosbags grouped by commit
    grouped = await get_pending_rosbags_grouped_by_commit()

    if not grouped:
        return {"status": "idle", "message": "No pending rosbags"}

    total_rosbags = sum(len(bags) for bags in grouped.values())
    log(f"Found {total_rosbags} pending rosbag(s) in {len(grouped)} commit group(s)")

    overall_results = {
        "status": "completed",
        "total": total_rosbags,
        "success": 0,
        "failed": 0,
        "commit_groups": []
    }

    # Process each commit group
    for commit_hash, rosbags in grouped.items():
        group_results = await process_commit_group(commit_hash, rosbags)
        overall_results["success"] += group_results["success"]
        overall_results["failed"] += group_results["failed"]
        overall_results["commit_groups"].append(group_results)

    log(f"Processing complete: {overall_results['success']} success, "
        f"{overall_results['failed']} failed")

    return overall_results


async def process_commit_group(
    commit_hash: str,
    rosbags: list[RosbagMetadata]
) -> dict:
    """
    Process all rosbags for a specific commit hash.

    Args:
        commit_hash: Git commit hash for turtle_interfaces
        rosbags: List of rosbags using this commit

    Returns:
        Dict with processing results
    """
    results = {
        "commit": commit_hash[:7],
        "total": len(rosbags),
        "success": 0,
        "failed": 0,
        "errors": []
    }

    log(f"Processing {len(rosbags)} rosbag(s) for commit {commit_hash[:7]}")

    # Step 1: Ensure build is cached
    build_success, build_msg = ensure_build_cached(commit_hash)
    cache_was_hit = "Using cached" in build_msg

    if not build_success:
        log(f"Build failed for commit {commit_hash[:7]}: {build_msg}", "ERROR")
        # Mark all rosbags as failed, log to each rosbag's log file
        for rosbag in rosbags:
            with ProcessingLogger(rosbag.directory_path) as logger:
                logger.info(f"Processing started for {rosbag.filename}")
                _log_rosbag_context(logger, rosbag, commit_hash)
                logger.error(f"Build failed: {build_msg}")

            await update_rosbag_state(
                rosbag.id,
                state="failed",
                error_message=f"Build failed: {build_msg}"
            )
            results["failed"] += 1
            results["errors"].append(f"{rosbag.filename}: Build failed")
        return results

    # Step 2: Get source command for cached build
    source_cmd = get_source_command(commit_hash)

    if not source_cmd:
        error = "Failed to get source command for cached build"
        log(error, "ERROR")
        for rosbag in rosbags:
            with ProcessingLogger(rosbag.directory_path) as logger:
                logger.info(f"Processing started for {rosbag.filename}")
                _log_rosbag_context(logger, rosbag, commit_hash)
                logger.info(f"Build cache: {'hit' if cache_was_hit else 'freshly built'}")
                logger.error(error)

            await update_rosbag_state(
                rosbag.id,
                state="failed",
                error_message=error
            )
            results["failed"] += 1
        return results

    # Step 3: Process each rosbag
    for rosbag in rosbags:
        log(f"  Processing: {rosbag.filename}")

        # Mark as processing
        await update_rosbag_state(
            rosbag.id,
            state="processing"
        )

        # Create per-rosbag logger with full diagnostic context
        logger = ProcessingLogger(rosbag.directory_path)
        logger.info(f"Processing started for {rosbag.filename}")
        _log_rosbag_context(logger, rosbag, commit_hash)
        logger.info(f"Build cache: {'hit' if cache_was_hit else 'freshly built'}")
        logger.info(f"Source command: {source_cmd}")

        # Process the rosbag
        success, error_msg = await process_rosbag(
            rosbag,
            source_cmd,
            logger
        )

        if success:
            logger.info("Processing completed successfully")
            logger.close()

            # Mark as ready
            await update_rosbag_state(
                rosbag.id,
                state="ready"
            )

            # Update mat file flags based on what was actually generated
            await update_rosbag_mat_flags(rosbag.id, rosbag.directory_path)

            # Get finished_status from rosbag_info.mat and update DB
            finished_status = get_finished_status(rosbag.directory_path)
            await update_rosbag_finished_status(rosbag.id, finished_status)
            await update_rosbag_failed(rosbag.id, False)

            results["success"] += 1
            log(f"  ✓ Completed: {rosbag.filename}")

        else:
            logger.error(f"Processing failed: {error_msg}")
            logger.close()

            # Mark as failed
            await update_rosbag_state(
                rosbag.id,
                state="failed",
                error_message=error_msg
            )

            # Set failed=True, finished_status=False on failure
            await update_rosbag_failed(rosbag.id, True)
            await update_rosbag_finished_status(rosbag.id, False)

            results["failed"] += 1
            results["errors"].append(f"{rosbag.filename}: {error_msg}")
            log(f"  ✗ Failed: {rosbag.filename} - {error_msg}", "ERROR")

    return results


def log(message: str, level: str = "INFO") -> None:
    """Log a message with timestamp."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{level}] {message}")


def _log_rosbag_context(logger: ProcessingLogger, rosbag: RosbagMetadata, commit_hash: str):
    """Log diagnostic context about the rosbag for debugging failures."""
    logger.info(f"Rosbag date: {rosbag.rosbag_date or 'unknown'}")
    logger.info(f"Mission type: {rosbag.mission_type or 'unknown'}")
    logger.info(f"Git commit: {commit_hash}")
    logger.info(f"Directory: {rosbag.directory_path}")


async def process_rosbag(
    rosbag: RosbagMetadata,
    source_cmd: str,
    logger: ProcessingLogger = None
) -> tuple[bool, str]:
    """
    Process a single rosbag with all operations.

    Args:
        rosbag: RosbagMetadata object
        source_cmd: Bash source command for ROS2 environment
        logger: ProcessingLogger instance for this rosbag

    Returns:
        Tuple of (success, error_message)
    """
    rosbag_dir = rosbag.directory_path

    if not os.path.isdir(rosbag_dir):
        return False, f"Rosbag directory not found: {rosbag_dir}"

    # Run operations with mission type for filtering
    # (inspection missions skip all operations)
    success, error_msg = await run_all_operations(
        rosbag_dir,
        source_cmd,
        mission_type=rosbag.mission_type,
        logger=logger
    )

    return success, error_msg





async def run_processor(interval: int = DEFAULT_INTERVAL, once: bool = False) -> None:
    """
    Main processor loop.

    Args:
        interval: Seconds between processing cycles
        once: If True, run once and exit
    """
    log("=" * 60)
    log("Rosbag Background Processor Started")
    log(f"  Processing interval: {interval}s")
    log(f"  Mode: {'single run' if once else 'continuous'}")
    log("=" * 60)

    # Initialize database
    await init_database()

    while True:
        try:
            results = await process_pending_rosbags()

            if results["status"] == "idle":
                log("No pending rosbags, waiting...")

        except Exception as e:
            log(f"Error in processing loop: {e}", "ERROR")
            import traceback
            traceback.print_exc()

        if once:
            log("Single run complete, exiting")
            break

        # Wait before next cycle
        await asyncio.sleep(interval)


def main():
    """Entry point for the processor."""
    parser = argparse.ArgumentParser(
        description="Background processor for rosbag processing pipeline"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL,
        help=f"Seconds between processing cycles (default: {DEFAULT_INTERVAL})"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit (for testing)"
    )

    args = parser.parse_args()

    try:
        asyncio.run(run_processor(interval=args.interval, once=args.once))
    except KeyboardInterrupt:
        log("Processor stopped by user")
        sys.exit(0)


if __name__ == "__main__":
    main()
