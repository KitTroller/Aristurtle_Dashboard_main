"""
Python Library of Rosbag and Params Uploading

This module provides functions for:
- Processing single directory rosbags
- Processing single params directories (associated with rosbags)
- Handling batch of rosbags/params in a directory
- Handling .zip and .tar.gz files (including mixed rosbag+params archives)
"""
from fastapi import UploadFile, HTTPException
from typing import List, Optional
import os
import shutil
from datetime import datetime
import re
import tempfile
import zipfile
import tarfile


from ..database.models import RosbagMetadata, RosbagUploadResponse, BulkUploadResponse, UploadFailure

from ..database.database import (
    add_rosbag,
    get_rosbag_by_filename,
    update_rosbag_has_params
)
from .git_manager import (
    get_commit_before_date,
    validate_commit_for_rosbag,
    ensure_latest_commits
)

from ..database.metadata import (
    get_rosbag_metadata,
    calculate_directory_size
)

from ..config import ROSBAG_STORAGE_DIR

os.makedirs(ROSBAG_STORAGE_DIR, exist_ok=True)

# Main
async def process_single_rosbag_directory(
    rosbag_dir_path: str,
    directory_name: str,
) -> RosbagUploadResponse:
    """
    Process a single rosbag directory: parse metadata, resolve git commit, store in database.

    Flat storage: ROSBAG_STORAGE_DIR/rosbag_name/
    All files (metadata.yaml, *.db3, *.mcap, *.mat) go directly in the rosbag directory.

    Args:
        rosbag_dir_path: Path to the rosbag directory on disk
        directory_name: Name of the rosbag directory

    Returns:
        RosbagUploadResponse with upload details

    Raises:
        HTTPException if duplicate found
        Exception on other processing errors
    """
    # DUPLICATE DETECTION: Check if rosbag with this name already exists
    existing_rosbag = await get_rosbag_by_filename(directory_name)
    if existing_rosbag:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate rosbag: '{directory_name}' already exists "
                   f"(ID: {existing_rosbag.id}, uploaded: {existing_rosbag.upload_time})"
        )

    # ---------------------------------------------------- #
    # Flat storage: files go directly into ROSBAG_STORAGE_DIR/rosbag_name/
    # Move the CONTENTS of rosbag_dir_path to final_dir
    # ------------------------------------------------------- #

    # Parse rosbag name to get date and mission type
    rosbag_date, mission_type = parse_rosbag_name(directory_name)

    # Extract car, academic year, and normalized mission using metadata.py
    metadata_dict = get_rosbag_metadata(rosbag_date, mission_type)
    car = metadata_dict['car']
    academic_year = metadata_dict['academic_year']
    normalized_mission = metadata_dict['normalized_mission']

    # Calculate total directory size
    total_size = calculate_directory_size(rosbag_dir_path)

    # Resolve git commit from turtle_interfaces based on rosbag date
    git_commit = None

    if rosbag_date:
        # Ensure we have latest commits (pulls once per day)
        ensure_latest_commits()

        git_commit = get_commit_before_date(rosbag_date)
        if git_commit:
            validate_commit_for_rosbag(rosbag_date, git_commit)
            print(f"✓ Resolved git commit: {git_commit} for rosbag date {rosbag_date}")
        else:
            print(f"⚠️  Could not resolve git commit for date {rosbag_date}")
            git_commit = "unknown"
    else:
        print(f"⚠️  Could not parse rosbag date, git commit set to 'unknown'")

    # ------------------------------------------------------- #

    # Flat directory path: ROSBAG_STORAGE_DIR/rosbag_name/
    final_dir = os.path.join(ROSBAG_STORAGE_DIR, directory_name)

    # Create parent directories if needed
    os.makedirs(final_dir, exist_ok=True)

    # Move CONTENTS of rosbag_dir_path to final_dir (flat storage)
    # Don't move the parent directory itself - just the files inside
    for item in os.listdir(rosbag_dir_path):
        src = os.path.join(rosbag_dir_path, item)
        dst = os.path.join(final_dir, item)
        shutil.move(src, dst)

    # Clean up the now-empty source temp directory
    if os.path.exists(rosbag_dir_path) and rosbag_dir_path != final_dir:
        try:
            os.rmdir(rosbag_dir_path)  # Only removes if empty
            print(f"🧹 Cleaned up temp directory: {os.path.basename(rosbag_dir_path)}")
        except OSError:
            # Directory not empty or other error - leave it
            pass

    print(f"📁 Flat storage: {final_dir}")


    # Create metadata object (without ID yet)
    metadata = RosbagMetadata(
        filename=directory_name,
        git_commit=git_commit,
        upload_time=datetime.now().isoformat(),
        rosbag_date=rosbag_date,
        mission_type=normalized_mission,
        car=car,
        academic_year=academic_year,
        total_size=total_size,
        directory_path=final_dir 
    )
    # Missing fields (that db expects):
    # id, state, error_message. The 2 latter
    # get updated by processor.py
    
    # Save to database to get ID (directory_path will be updated below)
    rosbag_id = await add_rosbag(metadata)

    return RosbagUploadResponse(
        id=rosbag_id,
        message="Rosbag directory uploaded successfully",
        filename=directory_name,
        git_commit=git_commit if git_commit else "unknown"
    )


async def handle_archive_upload(
    archive_file: UploadFile
) -> BulkUploadResponse:
    """
    Handle bulk upload from archive file (.zip or .tar.gz).

    Extracts archive, finds rosbag AND params directories, processes rosbags
    first (so params can match), then processes params.

    Args:
        archive_file: Uploaded archive file (.zip or .tar.gz)

    Returns:
        BulkUploadResponse with successes and failures
    """
    extract_dir = None

    try:
        print(f"📦 Extracting archive file: {archive_file.filename}")
        extract_dir = extract_archive_to_temp(archive_file)

        # Find both rosbag and params directories
        print(f"🔍 Searching for rosbag and params directories...")
        rosbag_dirs = find_rosbag_directories(extract_dir)
        params_dirs = find_params_directories(extract_dir)

        total_found = len(rosbag_dirs) + len(params_dirs)
        if total_found == 0:
            raise HTTPException(
                status_code=400,
                detail="No valid rosbag or params directories found in archive. "
                       "Rosbags must contain metadata.yaml and at least one .db3 file. "
                       "Params must start with 'params_' and contain .yaml files."
            )

        if rosbag_dirs:
            print(f"✓ Found {len(rosbag_dirs)} rosbag director{'y' if len(rosbag_dirs) == 1 else 'ies'}")
        if params_dirs:
            print(f"✓ Found {len(params_dirs)} params director{'y' if len(params_dirs) == 1 else 'ies'}")

        successes = []
        failures = []

        # PHASE 1: Process rosbags first (so params can find them in DB)
        for rosbag_dir in rosbag_dirs:
            directory_name = os.path.basename(rosbag_dir)

            try:
                is_valid, error_msg = validate_rosbag_naming_convention(directory_name)
                if not is_valid:
                    failures.append(UploadFailure(
                        filename=directory_name,
                        error=error_msg
                    ))
                    print(f"✗ Rejected: {directory_name} - Invalid naming convention")
                    continue

                temp_storage_dir = os.path.join(
                    ROSBAG_STORAGE_DIR,
                    f"temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{directory_name}"
                )
                shutil.move(rosbag_dir, temp_storage_dir)

                result = await process_single_rosbag_directory(temp_storage_dir, directory_name)
                successes.append(result)
                print(f"✓ Processed: {directory_name} (ID: {result.id})")

            except Exception as e:
                failures.append(UploadFailure(
                    filename=directory_name,
                    error=str(e)
                ))
                print(f"✗ Failed: {directory_name} - {str(e)}")

                failed_dir = os.path.join(
                    ROSBAG_STORAGE_DIR,
                    f"temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{directory_name}"
                )
                if os.path.exists(failed_dir):
                    shutil.rmtree(failed_dir)

        # PHASE 2: Process params (rosbags now exist in DB)
        for params_dir in params_dirs:
            directory_name = os.path.basename(params_dir)

            try:
                is_valid, error_msg = validate_params_naming_convention(directory_name)
                if not is_valid:
                    failures.append(UploadFailure(
                        filename=directory_name,
                        error=error_msg
                    ))
                    print(f"✗ Rejected: {directory_name} - Invalid naming convention")
                    continue

                result = await process_single_params_directory(params_dir, directory_name)
                successes.append(result)
                print(f"✓ Params linked: {directory_name} (ID: {result.id})")

            except Exception as e:
                failures.append(UploadFailure(
                    filename=directory_name,
                    error=str(e)
                ))
                print(f"✗ Failed: {directory_name} - {str(e)}")

        return BulkUploadResponse(
            total=total_found,
            successful=len(successes),
            failed=len(failures),
            successes=successes,
            failures=failures
        )

    finally:
        if extract_dir and os.path.exists(extract_dir):
            temp_parent = os.path.dirname(extract_dir)
            if temp_parent and os.path.exists(temp_parent) and "rosbag_archive_" in temp_parent:
                shutil.rmtree(temp_parent)
                print(f"🧹 Cleaned up temporary extraction directory")


async def handle_bulk_directory_upload(
    files: List[UploadFile]
) -> BulkUploadResponse:
    """
    Handle bulk directory upload containing multiple rosbag/params subdirectories.

    Saves files to temp, finds rosbag and params subdirectories,
    processes rosbags first (so params can match), then params.

    Args:
        files: List of uploaded files from directory
    Returns:
        BulkUploadResponse with successes and failures
    """
    temp_dir = None

    try:
        print(f"📁 Bulk directory upload: {len(files)} files")
        temp_dir = tempfile.mkdtemp(prefix="rosbag_bulk_dir_")

        for file in files:
            file_path = os.path.join(temp_dir, file.filename)
            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            with open(file_path, "wb") as f:
                shutil.copyfileobj(file.file, f)

        # Find both rosbag and params directories
        print(f"🔍 Searching for rosbag and params subdirectories...")
        rosbag_dirs = find_rosbag_directories(temp_dir)
        params_dirs = find_params_directories(temp_dir)

        total_found = len(rosbag_dirs) + len(params_dirs)
        if total_found == 0:
            raise HTTPException(
                status_code=400,
                detail="No valid rosbag or params directories found in uploaded directory. "
                       "Rosbags must contain metadata.yaml and at least one .db3 file. "
                       "Params must start with 'params_' and contain .yaml files."
            )

        if rosbag_dirs:
            print(f"✓ Found {len(rosbag_dirs)} rosbag director{'y' if len(rosbag_dirs) == 1 else 'ies'}")
        if params_dirs:
            print(f"✓ Found {len(params_dirs)} params director{'y' if len(params_dirs) == 1 else 'ies'}")

        successes = []
        failures = []

        # PHASE 1: Process rosbags first
        for rosbag_dir in rosbag_dirs:
            directory_name = os.path.basename(rosbag_dir)

            try:
                is_valid, error_msg = validate_rosbag_naming_convention(directory_name)
                if not is_valid:
                    failures.append(UploadFailure(
                        filename=directory_name,
                        error=error_msg
                    ))
                    print(f"✗ Rejected: {directory_name} - Invalid naming convention")
                    continue

                temp_storage_dir = os.path.join(
                    ROSBAG_STORAGE_DIR,
                    f"temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{directory_name}"
                )
                shutil.move(rosbag_dir, temp_storage_dir)

                result = await process_single_rosbag_directory(temp_storage_dir, directory_name)
                successes.append(result)
                print(f"✓ Processed: {directory_name} (ID: {result.id})")

            except Exception as e:
                failures.append(UploadFailure(
                    filename=directory_name,
                    error=str(e)
                ))
                print(f"✗ Failed: {directory_name} - {str(e)}")

                failed_dir = os.path.join(
                    ROSBAG_STORAGE_DIR,
                    f"temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{directory_name}"
                )
                if os.path.exists(failed_dir):
                    shutil.rmtree(failed_dir)

        # PHASE 2: Process params (rosbags now exist in DB)
        for params_dir in params_dirs:
            directory_name = os.path.basename(params_dir)

            try:
                is_valid, error_msg = validate_params_naming_convention(directory_name)
                if not is_valid:
                    failures.append(UploadFailure(
                        filename=directory_name,
                        error=error_msg
                    ))
                    print(f"✗ Rejected: {directory_name} - Invalid naming convention")
                    continue

                result = await process_single_params_directory(params_dir, directory_name)
                successes.append(result)
                print(f"✓ Params linked: {directory_name} (ID: {result.id})")

            except Exception as e:
                failures.append(UploadFailure(
                    filename=directory_name,
                    error=str(e)
                ))
                print(f"✗ Failed: {directory_name} - {str(e)}")

        return BulkUploadResponse(
            total=total_found,
            successful=len(successes),
            failed=len(failures),
            successes=successes,
            failures=failures
        )

    finally:
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            print(f"🧹 Cleaned up temporary directory")


async def handle_directory_upload(
    files: List[UploadFile]
):
    """
    Handle directory upload - detects single rosbag, single params, or bulk upload.

    Routing logic:
    1. Bulk directory (multiple subdirs) → handle_bulk_directory_upload
    2. Single params directory (params_ prefix, .yaml files) → params processing
    3. Single rosbag directory (metadata.yaml + .db3) → rosbag processing

    Args:
        files: List of files from webkitdirectory upload
    Returns:
        RosbagUploadResponse for single upload, or
        BulkUploadResponse for directory containing multiple items
    """
    # Check if this is a bulk directory upload (contains multiple subdirs)
    if detect_bulk_directory_upload(files):
        print(f"📦 Routing to bulk directory processing")
        return await handle_bulk_directory_upload(files)

    # Extract directory name from first file's path
    first_file_path = files[0].filename
    directory_name = first_file_path.split('/')[0] if '/' in first_file_path else first_file_path.split('\\')[0]

    # Detect params directory (params_ prefix + only .yaml files)
    if directory_name.startswith('params_'):
        return await _handle_single_params_upload(files, directory_name)

    # Otherwise, validate and process as single rosbag
    if not validate_rosbag_directory_format(files):
        raise HTTPException(
            status_code=400,
            detail="Invalid rosbag structure. Must contain metadata.yaml and at least one .db3 file at root level. "
                   "If uploading a folder containing multiple rosbags, ensure each rosbag is in its own subdirectory."
        )

    # Validate naming convention
    is_valid, error_msg = validate_rosbag_naming_convention(directory_name)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)

    # Create temporary directory for upload
    temp_dir = os.path.join(ROSBAG_STORAGE_DIR, f"temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    os.makedirs(temp_dir, exist_ok=True)

    try:
        # Save all uploaded files, preserving directory structure
        for uploaded_file in files:
            file_relative_path = uploaded_file.filename
            if '/' in file_relative_path:
                file_relative_path = '/'.join(file_relative_path.split('/')[1:])
            elif '\\' in file_relative_path:
                file_relative_path = '\\'.join(file_relative_path.split('\\')[1:])

            file_path = os.path.join(temp_dir, file_relative_path)
            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(uploaded_file.file, buffer)

        result = await process_single_rosbag_directory(temp_dir, directory_name)
        return result

    except HTTPException:
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
        raise
    except Exception as e:
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


async def _handle_single_params_upload(
    files: List[UploadFile],
    directory_name: str
):
    """
    Handle single params directory upload from webkitdirectory.

    Args:
        files: List of uploaded files from the params directory
        directory_name: Name of the params directory

    Returns:
        RosbagUploadResponse with params upload details
    """
    # Validate naming convention
    is_valid, error_msg = validate_params_naming_convention(directory_name)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error_msg)

    # Save files to temp directory
    temp_dir = os.path.join(ROSBAG_STORAGE_DIR, f"temp_params_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    os.makedirs(temp_dir, exist_ok=True)

    try:
        for uploaded_file in files:
            file_relative_path = uploaded_file.filename
            if '/' in file_relative_path:
                file_relative_path = '/'.join(file_relative_path.split('/')[1:])
            elif '\\' in file_relative_path:
                file_relative_path = '\\'.join(file_relative_path.split('\\')[1:])

            file_path = os.path.join(temp_dir, file_relative_path)
            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(uploaded_file.file, buffer)

        result = await process_single_params_directory(temp_dir, directory_name)
        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Params upload failed: {str(e)}")
    finally:
        # Always clean up temp — files were copied, not moved
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)


def find_rosbag_directories(root_path: str, max_depth: int = 10) -> List[str]:
    """
    Recursively find all rosbag directories within a root directory.

    Args:
        root_path: Root directory to search
        max_depth: Maximum depth to search (safety limit)

    Returns:
        List of paths to rosbag directories
    """
    rosbag_dirs = []

    def search_recursive(current_path: str, depth: int):
        if depth > max_depth:
            return

        try:
            # Check if current directory is a rosbag
            if is_valid_rosbag_directory(current_path):
                rosbag_dirs.append(current_path)
                # Don't search subdirectories of a rosbag directory
                return

            # Search subdirectories
            for item in os.listdir(current_path):
                item_path = os.path.join(current_path, item)
                if os.path.isdir(item_path):
                    search_recursive(item_path, depth + 1)

        except (PermissionError, OSError):
            # Skip directories we can't access
            pass

    search_recursive(root_path, 0)
    return rosbag_dirs


def find_params_directories(root_path: str, max_depth: int = 10) -> List[str]:
    """
    Recursively find all params directories within a root directory.

    Args:
        root_path: Root directory to search
        max_depth: Maximum depth to search (safety limit)

    Returns:
        List of paths to params directories
    """
    params_dirs = []

    def search_recursive(current_path: str, depth: int):
        if depth > max_depth:
            return

        try:
            if is_params_directory(current_path):
                params_dirs.append(current_path)
                return

            for item in os.listdir(current_path):
                item_path = os.path.join(current_path, item)
                if os.path.isdir(item_path):
                    search_recursive(item_path, depth + 1)

        except (PermissionError, OSError):
            pass

    search_recursive(root_path, 0)
    return params_dirs


def detect_bulk_directory_upload(files: List[UploadFile]) -> bool:
    """
    Check if uploaded directory contains multiple rosbag subdirectories.

    Returns True if files indicate structure like:
        parent/rosbag1/metadata.yaml
        parent/rosbag1/file.db3
        parent/rosbag2/metadata.yaml
        parent/rosbag2/file.db3

    This means the user uploaded a directory containing multiple rosbags,
    not a single rosbag directory.

    Args:
        files: List of uploaded files

    Returns:
        True if bulk directory upload (multiple subdirs), False if single rosbag
    """
    # Check if any files have depth > 2 (parent/subdir/file or deeper)
    max_depth = max(len(f.filename.split('/')) for f in files)

    if max_depth < 3:
        # All files at depth 1 or 2, likely single rosbag
        return False

    # Files at depth 3+, check if we have multiple subdirectories
    # Extract unique subdirectory names at level 2
    subdirs = set()
    for f in files:
        parts = f.filename.split('/')
        if len(parts) >= 3:  # parent/subdir/file
            subdirs.add(parts[1])  # Get subdir name

    # If we have multiple subdirectories, it's a bulk upload
    has_multiple_subdirs = len(subdirs) > 1

    if has_multiple_subdirs:
        print(f"🔍 Detected bulk directory upload: {len(subdirs)} subdirectories found")

    return has_multiple_subdirs


def is_archive_file(file: UploadFile) -> bool:
    """
    Check if an uploaded file is a supported archive file (.zip or .tar.gz).

    Args:
        file: Uploaded file

    Returns:
        True if archive file, False otherwise
    """
    filename_lower = file.filename.lower()
    return filename_lower.endswith('.zip') or filename_lower.endswith('.tar.gz')


def extract_archive_to_temp(file: UploadFile) -> str:
    """
    Extract archive file (.zip or .tar.gz) to a temporary directory.

    Args:
        file: Archive file to extract

    Returns:
        Path to temporary directory containing extracted files

    Raises:
        ValueError: If unsupported archive format
    """
    filename = file.filename.lower()

    # Create temp directory
    temp_dir = tempfile.mkdtemp(prefix="rosbag_archive_")

    # Save archive file temporarily
    archive_path = os.path.join(temp_dir, file.filename)
    with open(archive_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Extract archive
    extract_dir = os.path.join(temp_dir, "extracted")
    os.makedirs(extract_dir, exist_ok=True)

    try:
        if filename.endswith('.tar.gz'):
            # Extract tar.gz
            with tarfile.open(archive_path, 'r:gz') as tar_ref:
                tar_ref.extractall(extract_dir)
        elif filename.endswith('.zip'):
            # Extract zip
            with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
        else:
            raise ValueError(f"Unsupported archive format: {file.filename}")
    except Exception as e:
        # Clean up on error
        shutil.rmtree(temp_dir)
        raise

    # Remove the archive file, keep extracted contents
    os.remove(archive_path)

    return extract_dir


def parse_rosbag_name(directory_name: str) -> tuple:
    """
    Parse rosbag directory name to extract date and mission type.

    Expected format: rosbag2_YYYY_MM_DD_HH-MM-SS_<mission>
    Example: rosbag2_2025_10_13_11-51-30_autoX

    Args:
        directory_name: The rosbag directory name

    Returns:
        Tuple of (rosbag_date_iso, mission_type) or (None, None) if parsing fails
    """
    # Pattern: rosbag2_YYYY_MM_DD_HH-MM-SS_mission
    pattern = r'rosbag2_(\d{4})_(\d{2})_(\d{2})_(\d{2})-(\d{2})-(\d{2})_(\w+)'
    match = re.match(pattern, directory_name)

    if not match:
        print(f"⚠️  Could not parse rosbag name: {directory_name}")
        return (None, None)

    year, month, day, hour, minute, second, mission = match.groups()

    # Create ISO format datetime string
    rosbag_date_iso = f"{year}-{month}-{day}T{hour}:{minute}:{second}"
    mission_type = mission

    return (rosbag_date_iso, mission_type)


def parse_params_name(directory_name: str) -> tuple:
    """
    Parse params directory name to extract date and mission type.

    Expected format: params_YYYY_MM_DD_HH-MM-SS_<mission>
    Example: params_2025_05_19_07-33-48_autoX

    Args:
        directory_name: The params directory name

    Returns:
        Tuple of (params_date_iso, mission_type) or (None, None) if parsing fails
    """
    pattern = r'params_(\d{4})_(\d{2})_(\d{2})_(\d{2})-(\d{2})-(\d{2})_(\w+)'
    match = re.match(pattern, directory_name)

    if not match:
        print(f"⚠️  Could not parse params name: {directory_name}")
        return (None, None)

    year, month, day, hour, minute, second, mission = match.groups()
    params_date_iso = f"{year}-{month}-{day}T{hour}:{minute}:{second}"
    return (params_date_iso, mission)


def params_to_rosbag_filename(params_dirname: str) -> Optional[str]:
    """
    Convert a params directory name to the corresponding rosbag filename.

    Replaces 'params_' prefix with 'rosbag2_' — the date+mission suffix is identical.

    Args:
        params_dirname: e.g. 'params_2025_05_19_07-33-48_autoX'

    Returns:
        Rosbag filename e.g. 'rosbag2_2025_05_19_07-33-48_autoX', or None if invalid
    """
    if not params_dirname.startswith('params_'):
        return None
    return 'rosbag2_' + params_dirname[len('params_'):]


def is_params_directory(dir_path: str) -> bool:
    """
    Check if a directory is a valid params directory.

    A params directory:
    - Has a name starting with 'params_'
    - Contains at least one .yaml file
    - Does NOT contain metadata.yaml or .db3 files (those are rosbag dirs)

    Args:
        dir_path: Path to directory to check

    Returns:
        True if valid params directory
    """
    try:
        if not os.path.isdir(dir_path):
            return False

        dirname = os.path.basename(dir_path)
        if not dirname.startswith('params_'):
            return False

        files = os.listdir(dir_path)
        has_yaml = any(f.endswith('.yaml') for f in files)
        has_db3 = any(f.endswith('.db3') for f in files)
        has_metadata = 'metadata.yaml' in files

        # Params dirs have yaml files but NOT rosbag markers
        return has_yaml and not has_db3 and not has_metadata
    except Exception:
        return False


def validate_params_naming_convention(directory_name: str) -> tuple[bool, str]:
    """
    Validate that params directory name follows naming convention.

    Args:
        directory_name: The params directory name to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    params_date, mission_type = parse_params_name(directory_name)

    if params_date is None or mission_type is None:
        error_msg = (
            f"Invalid params naming convention: '{directory_name}'\n\n"
            f"Expected format: params_YYYY_MM_DD_HH-MM-SS_missionType\n\n"
            f"Examples of valid names:\n"
            f"  • params_2024_12_03_15-11-27_autoX\n"
            f"  • params_2025_07_19_02-42-39_inspection\n"
            f"  • params_2025_07_19_14-12-52_trackDrive\n\n"
            f"Please rename your params directory and try uploading again."
        )
        return False, error_msg

    # Validate mission type
    metadata_dict = get_rosbag_metadata(params_date, mission_type)
    normalized_mission = metadata_dict['normalized_mission']

    if normalized_mission == "unknown":
        error_msg = (
            f"Unrecognized mission type in params name: '{directory_name}'\n\n"
            f"Mission type '{mission_type}' is not recognized.\n\n"
            f"Valid mission types: acceleration, inspection, trackDrive, autoX, "
            f"skidpad, ebstest, manual_mission"
        )
        return False, error_msg

    return True, ""


async def process_single_params_directory(
    params_dir_path: str,
    directory_name: str,
) -> RosbagUploadResponse:
    """
    Process a single params directory: match to rosbag, copy files, update DB.

    Args:
        params_dir_path: Path to the params directory on disk
        directory_name: Name of the params directory

    Returns:
        RosbagUploadResponse with upload details (reuses model for consistency)

    Raises:
        HTTPException if matching rosbag not found or params already exist
    """
    # Convert params name to rosbag filename
    rosbag_filename = params_to_rosbag_filename(directory_name)
    if not rosbag_filename:
        raise HTTPException(
            status_code=400,
            detail=f"Could not determine rosbag name from params '{directory_name}'"
        )

    # Look up matching rosbag in DB (any state is acceptable)
    rosbag = await get_rosbag_by_filename(rosbag_filename)
    if not rosbag:
        raise HTTPException(
            status_code=404,
            detail=f"No matching rosbag found for params '{directory_name}'. "
                   f"Expected rosbag: '{rosbag_filename}'. "
                   f"Upload the rosbag first, then upload params."
        )

    # Reject if params already exist
    if rosbag.has_params:
        raise HTTPException(
            status_code=409,
            detail=f"Params already exist for rosbag '{rosbag_filename}' "
                   f"(ID: {rosbag.id}). Delete existing params first."
        )

    # Copy .yaml files to rosbag_dir/params/
    params_dest = os.path.join(rosbag.directory_path, "params")
    os.makedirs(params_dest, exist_ok=True)

    copied_files = []
    for item in os.listdir(params_dir_path):
        if item.endswith('.yaml'):
            src = os.path.join(params_dir_path, item)
            dst = os.path.join(params_dest, item)
            shutil.copy2(src, dst)
            copied_files.append(item)

    if not copied_files:
        # Clean up empty params dir
        os.rmdir(params_dest)
        raise HTTPException(
            status_code=400,
            detail=f"No .yaml files found in params directory '{directory_name}'"
        )

    # Update DB
    await update_rosbag_has_params(rosbag.id, True)

    print(f"✓ Params linked: {directory_name} → {rosbag_filename} "
          f"({len(copied_files)} files)")

    return RosbagUploadResponse(
        id=rosbag.id,
        message=f"Params uploaded: {len(copied_files)} file(s) linked to {rosbag_filename}",
        filename=directory_name,
        git_commit=rosbag.git_commit or "unknown"
    )


def format_rosbag_date_for_path(rosbag_date_iso: Optional[str]) -> str:
    """
    Convert ISO format rosbag date to Month_Day format for use in directory paths.

    Args:
        rosbag_date_iso: ISO format date string (YYYY-MM-DDTHH:MM:SS)

    Returns:
        Date in format: Month_Day (e.g., "July_13", "September_20")

    Examples:
        >>> format_rosbag_date_for_path("2025-10-13T11:51:30")
        'October_13'
        >>> format_rosbag_date_for_path("2025-07-19T02-42-39")
        'July_19'
    """
    if not rosbag_date_iso:
        return "Unknown"

    try:
        date_part = rosbag_date_iso.split('T')[0]
        year, month, day = date_part.split('-')

        month_names = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ]

        month_num = int(month)
        if 1 <= month_num <= 12:
            return f"{month_names[month_num - 1]}_{day}"
        else:
            return f"Unknown_{day}"
    except (ValueError, IndexError):
        return "Unknown"


def validate_rosbag_naming_convention(directory_name: str) -> tuple[bool, str]:
    """
    Validate that rosbag directory name follows naming convention.

    Checks:
    1. Name matches pattern: rosbag2_YYYY_MM_DD_HH-MM-SS_missionType
    2. Date can be parsed
    3. Mission type is recognized (not "unknown")

    Args:
        directory_name: The rosbag directory name to validate

    Returns:
        Tuple of (is_valid, error_message)
        - If valid: (True, "")
        - If invalid: (False, detailed_error_message)
    """
    # Check pattern match
    rosbag_date, mission_type = parse_rosbag_name(directory_name)

    if rosbag_date is None or mission_type is None:
        error_msg = (
            f"Invalid rosbag naming convention: '{directory_name}'\n\n"
            f"Expected format: rosbag2_YYYY_MM_DD_HH-MM-SS_missionType\n\n"
            f"Examples of valid names:\n"
            f"  • rosbag2_2024_12_03_15-11-27_autoX\n"
            f"  • rosbag2_2025_07_19_02-42-39_inspection\n"
            f"  • rosbag2_2025_07_19_14-12-52_trackDrive\n"
            f"  • rosbag2_2024_08_15_10-30-45_acceleration\n\n"
            f"Valid mission types: acceleration, inspection, trackDrive, autoX, skidpad, ebstest, manual_mission\n"
            f"(or abbreviations: acc, insp, trackD, track)\n\n"
            f"Please rename your rosbag directory and try uploading again."
        )
        return False, error_msg

    # Get metadata to check if mission is recognized
    metadata_dict = get_rosbag_metadata(rosbag_date, mission_type)
    normalized_mission = metadata_dict['normalized_mission']

    if normalized_mission == "unknown":
        error_msg = (
            f"Unrecognized mission type in rosbag name: '{directory_name}'\n\n"
            f"Mission type '{mission_type}' is not recognized.\n\n"
            f"Valid mission types:\n"
            f"  • acceleration (or: acc)\n"
            f"  • inspection (or: insp)\n"
            f"  • trackDrive (or: trackD, track)\n"
            f"  • autoX\n"
            f"  • skidpad\n"
            f"  • ebstest\n"
            f"  • manual_mission\n\n"
            f"Please rename your rosbag with a valid mission type and try again."
        )
        return False, error_msg

    # All checks passed
    return True, ""


def validate_rosbag_directory_format(files: List[UploadFile]) -> bool:
    """
    Validate that uploaded files constitute a valid rosbag directory.

    A valid rosbag directory must contain:
    - metadata.yaml at root level (depth 1: rosbag_name/metadata.yaml)
    - At least one .db3 file at root level

    This rejects directories containing subdirectories with rosbags.

    Args:
        files: List of uploaded files

    Returns:
        True if valid single rosbag structure, False otherwise
    """
    # Check that all files are at depth 1 (rosbag_name/filename only)
    for f in files:
        path_parts = f.filename.split('/')
        # Should be exactly 2 parts: directory_name/filename
        if len(path_parts) != 2:
            print(f"⚠️  File at wrong depth: {f.filename} (depth {len(path_parts)})")
            return False

    # Now check for required files at root level
    filenames = [f.filename.split('/')[-1] for f in files]

    has_metadata = 'metadata.yaml' in filenames
    has_db3 = any(fn.endswith('.db3') for fn in filenames)

    if not has_metadata:
        print("⚠️  No metadata.yaml found at root level")
    if not has_db3:
        print("⚠️  No .db3 file found at root level")

    return has_metadata and has_db3


def is_valid_rosbag_directory(dir_path: str) -> bool:
    """
    Check if a directory is a valid rosbag directory.

    A valid rosbag directory must contain:
    - metadata.yaml
    - At least one .db3 file

    Args:
        dir_path: Path to directory to check

    Returns:
        True if valid rosbag, False otherwise
    """
    try:
        if not os.path.isdir(dir_path):
            return False

        files = os.listdir(dir_path)

        # Check for metadata.yaml
        has_metadata = 'metadata.yaml' in files

        # Check for at least one .db3 file
        has_db3 = any(f.endswith('.db3') for f in files)

        return has_metadata and has_db3
    except Exception:
        return False