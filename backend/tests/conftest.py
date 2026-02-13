"""
Pytest configuration and fixtures for ROS2 Rosbag Manager tests.

This module provides shared fixtures and utilities for all tests.
"""

import pytest
import os
import shutil
import tempfile
import zipfile
from datetime import datetime
from fastapi.testclient import TestClient
import asyncio
import aiosqlite

# Set up the path correctly - we need to import from the src package
# Tests run from the 'backend' directory
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BACKEND_DIR, 'src')

# Add src to path
import sys
sys.path.insert(0, SRC_DIR)

# Import from the package - this works because src/ has __init__.py
from main import app
from database import init_database, DATABASE_PATH, add_rosbag
from models import RosbagMetadata


# ============================================================================
# Test Database Fixtures
# ============================================================================

@pytest.fixture(scope="function")
def test_db_path(tmp_path):
    """Provide a temporary database path for testing."""
    db_file = tmp_path / "test_rosbags.db"
    return str(db_file)


@pytest.fixture(scope="function")
async def clean_database(test_db_path, monkeypatch):
    """
    Provide a clean test database for each test.

    This fixture:
    - Creates a temporary database
    - Initializes the schema
    - Cleans up after the test
    """
    # Monkey patch DATABASE_PATH to use test database
    import database
    monkeypatch.setattr(database, "DATABASE_PATH", test_db_path)

    # Initialize database
    await init_database()

    yield test_db_path

    # Cleanup
    if os.path.exists(test_db_path):
        os.remove(test_db_path)


# ============================================================================
# Storage Directory Fixtures
# ============================================================================

@pytest.fixture(scope="function")
def test_storage_dir(tmp_path):
    """Provide a temporary storage directory for rosbags."""
    storage = tmp_path / "test_rosbags"
    storage.mkdir()
    return str(storage)


@pytest.fixture(scope="function")
def clean_storage(test_storage_dir, monkeypatch):
    """
    Provide clean storage directory and patch ROSBAG_STORAGE_DIR.
    """
    import main
    monkeypatch.setattr(main, "ROSBAG_STORAGE_DIR", test_storage_dir)

    yield test_storage_dir

    # Cleanup
    if os.path.exists(test_storage_dir):
        shutil.rmtree(test_storage_dir)


# ============================================================================
# Sample Rosbag Fixtures
# ============================================================================

@pytest.fixture
def sample_rosbag_dir(tmp_path):
    """
    Create a sample valid rosbag directory.

    Creates: rosbag2_2025_07_19_14-12-52_autoX/
    """
    rosbag_name = "rosbag2_2025_07_19_14-12-52_autoX"
    rosbag_dir = tmp_path / rosbag_name
    rosbag_dir.mkdir()

    # Create metadata.yaml
    metadata_content = """rosbag2_bagfile_information:
  version: 5
  storage_identifier: sqlite3
  relative_file_paths:
    - rosbag2_2025_07_19_14-12-52_autoX_0.db3
  duration:
    nanoseconds: 1000000000
  starting_time:
    nanoseconds_since_epoch: 1721393572000000000
  message_count: 100
"""
    (rosbag_dir / "metadata.yaml").write_text(metadata_content)

    # Create dummy .db3 file
    (rosbag_dir / f"{rosbag_name}_0.db3").write_bytes(b"FAKE_DB3_DATA")

    return rosbag_dir


@pytest.fixture
def acc_rosbag_dir(tmp_path):
    """Create rosbag with 'acc' mission type."""
    rosbag_name = "rosbag2_2024_05_21_10-06-06_acc"
    rosbag_dir = tmp_path / rosbag_name
    rosbag_dir.mkdir()

    metadata_content = """rosbag2_bagfile_information:
  version: 5
  storage_identifier: sqlite3
"""
    (rosbag_dir / "metadata.yaml").write_text(metadata_content)
    (rosbag_dir / f"{rosbag_name}_0.db3").write_bytes(b"FAKE_DB3_DATA")

    return rosbag_dir


@pytest.fixture
def trackd_rosbag_dir(tmp_path):
    """Create rosbag with 'trackD' mission type."""
    rosbag_name = "rosbag2_2025_10_13_14-20-04_trackD"
    rosbag_dir = tmp_path / rosbag_name
    rosbag_dir.mkdir()

    (rosbag_dir / "metadata.yaml").write_text("version: 5")
    (rosbag_dir / f"{rosbag_name}_0.db3").write_bytes(b"FAKE_DB3_DATA")

    return rosbag_dir


@pytest.fixture
def invalid_rosbag_no_metadata(tmp_path):
    """Create invalid rosbag - missing metadata.yaml"""
    rosbag_dir = tmp_path / "invalid_rosbag"
    rosbag_dir.mkdir()

    # Only db3, no metadata
    (rosbag_dir / "rosbag_0.db3").write_bytes(b"FAKE_DB3_DATA")

    return rosbag_dir


@pytest.fixture
def invalid_rosbag_no_db3(tmp_path):
    """Create invalid rosbag - missing .db3 file"""
    rosbag_dir = tmp_path / "invalid_rosbag"
    rosbag_dir.mkdir()

    # Only metadata, no db3
    (rosbag_dir / "metadata.yaml").write_text("version: 5")

    return rosbag_dir


@pytest.fixture
def unparseable_rosbag_dir(tmp_path):
    """Create rosbag with unparseable name format."""
    rosbag_dir = tmp_path / "invalid_name_format"
    rosbag_dir.mkdir()

    (rosbag_dir / "metadata.yaml").write_text("version: 5")
    (rosbag_dir / "data_0.db3").write_bytes(b"FAKE_DB3_DATA")

    return rosbag_dir


# ============================================================================
# ZIP File Fixtures
# ============================================================================

@pytest.fixture
def bulk_zip_file(tmp_path, sample_rosbag_dir, acc_rosbag_dir, trackd_rosbag_dir):
    """
    Create ZIP file with multiple valid rosbags.

    Contains:
    - rosbag2_2025_07_19_14-12-52_autoX
    - rosbag2_2024_05_21_10-06-06_acc
    - rosbag2_2025_10_13_14-20-04_trackD
    """
    zip_path = tmp_path / "bulk_rosbags.zip"

    with zipfile.ZipFile(zip_path, 'w') as zf:
        # Add first rosbag
        for file in sample_rosbag_dir.rglob('*'):
            if file.is_file():
                arcname = os.path.join(
                    sample_rosbag_dir.name,
                    file.relative_to(sample_rosbag_dir)
                )
                zf.write(file, arcname)

        # Add second rosbag
        for file in acc_rosbag_dir.rglob('*'):
            if file.is_file():
                arcname = os.path.join(
                    acc_rosbag_dir.name,
                    file.relative_to(acc_rosbag_dir)
                )
                zf.write(file, arcname)

        # Add third rosbag
        for file in trackd_rosbag_dir.rglob('*'):
            if file.is_file():
                arcname = os.path.join(
                    trackd_rosbag_dir.name,
                    file.relative_to(trackd_rosbag_dir)
                )
                zf.write(file, arcname)

    return zip_path


@pytest.fixture
def nested_zip_file(tmp_path, sample_rosbag_dir):
    """
    Create ZIP with rosbag in nested directory structure.

    Structure:
    competition_data/
      day1/
        morning/
          rosbag2_2025_07_19_14-12-52_autoX/
    """
    zip_path = tmp_path / "nested_rosbags.zip"

    with zipfile.ZipFile(zip_path, 'w') as zf:
        for file in sample_rosbag_dir.rglob('*'):
            if file.is_file():
                # Add with nested path
                arcname = os.path.join(
                    "competition_data",
                    "day1",
                    "morning",
                    sample_rosbag_dir.name,
                    file.relative_to(sample_rosbag_dir)
                )
                zf.write(file, arcname)

    return zip_path


@pytest.fixture
def empty_zip_file(tmp_path):
    """Create empty ZIP file (no rosbags)."""
    zip_path = tmp_path / "empty.zip"

    with zipfile.ZipFile(zip_path, 'w') as zf:
        # Add a dummy file but no rosbags
        zf.writestr("README.txt", "This ZIP has no rosbags")

    return zip_path


# ============================================================================
# FastAPI Test Client Fixtures
# ============================================================================

@pytest.fixture
def client():
    """Provide FastAPI test client."""
    return TestClient(app)


@pytest.fixture
async def client_with_clean_db(client, clean_database, clean_storage):
    """
    Provide test client with clean database and storage.

    Use this for tests that need isolated environment.
    """
    yield client


# ============================================================================
# Uploaded Rosbag Fixtures (for testing download/delete)
# ============================================================================

@pytest.fixture
async def uploaded_rosbag_id(clean_database, clean_storage, sample_rosbag_dir):
    """
    Upload a sample rosbag and return its ID.

    Use this for testing download and delete operations.
    """
    # Create metadata
    metadata = RosbagMetadata(
        filename=sample_rosbag_dir.name,
        git_commit="abc1234567890abcdef1234567890abcdef123456",
        upload_time=datetime.now().isoformat(),
        rosbag_date="2025-07-19T14:12:52",
        mission_type="autoX",
        car="Rhea",
        academic_year="2024-2025",
        total_size=1000,
        directory_path=str(sample_rosbag_dir)
    )

    # Add to database
    rosbag_id = await add_rosbag(metadata)

    return rosbag_id


# ============================================================================
# Helper Functions
# ============================================================================

def create_mock_rosbag(directory: str, name: str) -> str:
    """
    Helper to create a mock rosbag directory.

    Args:
        directory: Parent directory
        name: Rosbag directory name

    Returns:
        Path to created rosbag directory
    """
    rosbag_path = os.path.join(directory, name)
    os.makedirs(rosbag_path, exist_ok=True)

    # Create metadata.yaml
    with open(os.path.join(rosbag_path, "metadata.yaml"), 'w') as f:
        f.write("version: 5\n")

    # Create .db3 file
    with open(os.path.join(rosbag_path, f"{name}_0.db3"), 'wb') as f:
        f.write(b"FAKE_DB3_DATA")

    return rosbag_path


async def async_test_helper(coro):
    """Helper to run async tests."""
    return await coro


# ============================================================================
# Pytest Configuration
# ============================================================================

def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )
    config.addinivalue_line(
        "markers", "unit: marks tests as unit tests"
    )


# For async tests
@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()
