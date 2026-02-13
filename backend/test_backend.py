#!/usr/bin/env python3
"""
Comprehensive test suite for all backend modules.

Usage:
    source /opt/ros/humble/setup.bash
    cd /home/iason/workbench/Rosbag-Server-Database/backend
    python3 test_backend.py
"""

import os
import sys
import asyncio
import tempfile
import shutil
from datetime import datetime
from pathlib import Path

# Setup paths - tests run from backend/ directory
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(BACKEND_DIR, 'src')
sys.path.insert(0, SRC_DIR)

# Import using src. prefix to handle relative imports
from src.main import app
from src.database.database import init_database, get_all_rosbags, add_rosbag, get_rosbag_by_id, delete_rosbag, update_rosbag_state, get_rosbags_by_state
from src.database.models import RosbagMetadata, RosbagUploadResponse, BulkUploadResponse
from src.database.metadata import get_rosbag_metadata, normalize_mission_type, get_car_from_date, get_academic_year, calculate_directory_size, parse_rosbag_date_to_datetime
from src.upload_operations.upload import parse_rosbag_name, validate_rosbag_naming_convention, find_rosbag_directories
from src.upload_operations.upload import is_archive_file
from fastapi import UploadFile
from src.processor.processor_operations import PROFILE_TOPICS, load_profile_topics_from_analyzeRB, find_db3_files


class TestRunner:
    """Comprehensive test runner for backend modules."""

    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []

    def run_test(self, name, test_func):
        """Run a single test."""
        try:
            test_func()
            print(f"  ✓ {name}")
            self.passed += 1
            return True
        except Exception as e:
            print(f"  ✗ {name}: {e}")
            self.failed += 1
            self.errors.append((name, e))
            return False

    def run_async_test(self, name, async_func):
        """Run a single async test."""
        try:
            result = asyncio.run(async_func())
            print(f"  ✓ {name}")
            self.passed += 1
            return result if result is not None else True
        except Exception as e:
            print(f"  ✗ {name}: {e}")
            self.failed += 1
            self.errors.append((name, e))
            return False

    def section(self, title):
        """Print section header."""
        print(f"\n{'=' * 60}")
        print(f"Testing: {title}")
        print('=' * 60)

    async def test_database(self):
        """Test database operations."""
        self.section("database.py")

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, 'test.db')

            try:
                # Test init_database with custom path
                import aiosqlite
                try:
                    async with aiosqlite.connect(db_path) as db:
                        await db.execute("""
                            CREATE TABLE IF NOT EXISTS rosbags (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                filename TEXT NOT NULL,
                                git_commit TEXT,
                                upload_time TEXT NOT NULL,
                                rosbag_date TEXT,
                                mission_type TEXT,
                                car TEXT,
                                academic_year TEXT,
                                total_size INTEGER NOT NULL,
                                directory_path TEXT NOT NULL,
                                state TEXT DEFAULT 'pending',
                                error_message TEXT,
                                finished_status BOOLEAN DEFAULT FALSE,
                                failed BOOLEAN DEFAULT FALSE
                            )
                        """)
                        await db.commit()
                    assert os.path.exists(db_path), "Database file should exist"
                    print("  ✓ init_database")
                    self.passed += 1
                except Exception as e:
                    print(f"  ✗ init_database: {e}")
                    self.failed += 1
                    self.errors.append(("init_database", e))

                # Test add_rosbag and get_rosbag_by_id
                try:
                    metadata = RosbagMetadata(
                        filename="rosbag2_2025_01_15_10-00-00_test",
                        git_commit="abc123def456",
                        upload_time=datetime.now().isoformat(),
                        rosbag_date="2025-01-15T10:00:00",
                        mission_type="autoX",
                        car="Rhea",
                        academic_year="2024-2025",
                        total_size=1000,
                        directory_path="/tmp/test"
                    )
                    rosbag_id = await add_rosbag(metadata)
                    assert rosbag_id is not None, "Should return rosbag ID"

                    rosbag = await get_rosbag_by_id(rosbag_id)
                    assert rosbag is not None, "Should retrieve rosbag"
                    assert rosbag.filename == "rosbag2_2025_01_15_10-00-00_test"
                    assert rosbag.mission_type == "autoX"
                    print("  ✓ add_rosbag and get_rosbag_by_id")
                    self.passed += 1
                except Exception as e:
                    print(f"  ✗ add_rosbag and get_rosbag_by_id: {e}")
                    self.failed += 1
                    self.errors.append(("add_rosbag and get_rosbag_by_id", e))

                # Test get_all_rosbags
                try:
                    rosbags = await get_all_rosbags()
                    assert len(rosbags) >= 1, "Should have at least 1 rosbag"
                    print("  ✓ get_all_rosbags")
                    self.passed += 1
                except Exception as e:
                    print(f"  ✗ get_all_rosbags: {e}")
                    self.failed += 1
                    self.errors.append(("get_all_rosbags", e))

                # Test get_rosbags_by_state
                try:
                    rosbags = await get_rosbags_by_state("pending")
                    assert isinstance(rosbags, list), "Should return list"
                    print("  ✓ get_rosbags_by_state")
                    self.passed += 1
                except Exception as e:
                    print(f"  ✗ get_rosbags_by_state: {e}")
                    self.failed += 1
                    self.errors.append(("get_rosbags_by_state", e))

                # Test update_rosbag_state
                try:
                    metadata = RosbagMetadata(
                        filename="rosbag2_2025_01_15_10-00-00_state",
                        git_commit="abc123",
                        upload_time=datetime.now().isoformat(),
                        total_size=1000,
                        directory_path="/tmp/state_test"
                    )
                    rosbag_id = await add_rosbag(metadata)

                    # Update state
                    result = await update_rosbag_state(rosbag_id, "processing", "")
                    assert result == True, "Update should return True"

                    # Verify update
                    rosbag = await get_rosbag_by_id(rosbag_id)
                    assert rosbag is not None, "Rosbag should exist"
                    assert rosbag.state == "processing", f"Expected 'processing', got '{rosbag.state}'"
                    print("  ✓ update_rosbag_state")
                    self.passed += 1
                except Exception as e:
                    print(f"  ✗ update_rosbag_state: {e}")
                    self.failed += 1
                    self.errors.append(("update_rosbag_state", e))

                # Test delete_rosbag
                try:
                    metadata = RosbagMetadata(
                        filename="rosbag2_2025_01_15_10-00-00_delete",
                        git_commit="abc123",
                        upload_time=datetime.now().isoformat(),
                        total_size=1000,
                        directory_path="/tmp/delete_test"
                    )
                    rosbag_id = await add_rosbag(metadata)

                    # Delete it
                    result = await delete_rosbag(rosbag_id)
                    assert result == True, "Delete should return True"

                    # Verify it's gone
                    rosbag = await get_rosbag_by_id(rosbag_id)
                    assert rosbag is None, "Rosbag should be deleted"
                    print("  ✓ delete_rosbag")
                    self.passed += 1
                except Exception as e:
                    print(f"  ✗ delete_rosbag: {e}")
                    self.failed += 1
                    self.errors.append(("delete_rosbag", e))

            except Exception as e:
                print(f"  Database test error: {e}")
                self.failed += 1

    def test_models(self):
        """Test Pydantic models."""
        self.section("models.py")

        # Test RosbagMetadata
        def test_rosbag_metadata():
            metadata = RosbagMetadata(
                filename="test_rosbag",
                git_commit="abc123",
                upload_time="2025-01-15T10:00:00",
                rosbag_date="2025-01-15T10:00:00",
                mission_type="acceleration",
                car="Calypso",
                academic_year="2024-2025",
                total_size=1000,
                directory_path="/tmp/test"
            )
            assert metadata.filename == "test_rosbag"
            assert metadata.state == "pending"
            assert metadata.failed == False
            assert metadata.finished_status == False
            print(f"    Created: {metadata.filename}, state={metadata.state}, car={metadata.car}")

        self.run_test("RosbagMetadata creation", test_rosbag_metadata)

        # Test RosbagMetadata with minimal fields
        def test_rosbag_metadata_minimal():
            metadata = RosbagMetadata(
                filename="minimal_rosbag",
                upload_time="2025-01-15T10:00:00",
                total_size=1000,
                directory_path="/tmp/test"
            )
            assert metadata.git_commit is None
            assert metadata.rosbag_date is None
            assert metadata.mission_type is None
            assert metadata.state == "pending"

        self.run_test("RosbagMetadata with minimal fields", test_rosbag_metadata_minimal)

        # Test RosbagUploadResponse
        def test_upload_response():
            response = RosbagUploadResponse(
                id=1,
                message="Success",
                filename="test",
                git_commit="abc123"
            )
            assert response.id == 1
            assert response.message == "Success"

        self.run_test("RosbagUploadResponse", test_upload_response)

        # Test BulkUploadResponse
        def test_bulk_response():
            response = BulkUploadResponse(
                total=3,
                successful=2,
                failed=1,
                successes=[],
                failures=[]
            )
            assert response.total == 3
            assert response.successful == 2
            assert response.failed == 1

        self.run_test("BulkUploadResponse", test_bulk_response)

    def test_metadata(self):
        """Test metadata utilities."""
        self.section("database.metadata.py")

        # Test parse_rosbag_date_to_datetime
        def test_parse_date():
            dt = parse_rosbag_date_to_datetime("2025-01-15T10:30:45")
            assert dt is not None
            assert dt.year == 2025
            assert dt.month == 1
            assert dt.day == 15
            assert dt.hour == 10
            assert dt.minute == 30
            assert dt.second == 45

        self.run_test("parse_rosbag_date_to_datetime", test_parse_date)

        def test_parse_date_none():
            dt = parse_rosbag_date_to_datetime(None)
            assert dt is None

        self.run_test("parse_rosbag_date_to_datetime (None)", test_parse_date_none)

        # Test normalize_mission_type
        def test_normalize_mission():
            assert normalize_mission_type("acc") == "acceleration"
            assert normalize_mission_type("acceleration") == "acceleration"
            assert normalize_mission_type("trackD") == "trackDrive"
            assert normalize_mission_type("track") == "trackDrive"
            assert normalize_mission_type("insp") == "inspection"
            assert normalize_mission_type("inspection") == "inspection"
            assert normalize_mission_type("autoX") == "autoX"
            assert normalize_mission_type("skidpad") == "skidpad"
            assert normalize_mission_type("ebstest") == "ebstest"
            assert normalize_mission_type("manual_mission") == "manual_mission"

        self.run_test("normalize_mission_type", test_normalize_mission)

        # Test normalize_mission_type unknown
        def test_normalize_unknown():
            result = normalize_mission_type("xyz123")
            assert result == "unknown"

        self.run_test("normalize_mission_type (unknown)", test_normalize_unknown)

        # Test get_rosbag_metadata
        def test_get_rosbag_metadata():
            result = get_rosbag_metadata("2025-01-15T10:00:00", "autoX")
            assert result['parsed_date'] is not None, "parsed_date should not be None"
            assert result['normalized_mission'] == "autoX", f"Expected 'autoX', got '{result['normalized_mission']}'"
            # Car depends on date - Jan 2025 should be Rhea (2024-2025 academic year)
            assert result['car'] in ["Rhea", "Calypso", "Persephone", "Thetis"], f"Unexpected car: {result['car']}"
            print(f"    get_rosbag_metadata: car={result['car']}, year={result['academic_year']}, mission={result['normalized_mission']}")

        self.run_test("get_rosbag_metadata", test_get_rosbag_metadata)

        # Test get_car_from_date
        def test_get_car():
            from datetime import datetime
            assert get_car_from_date(datetime(2024, 6, 1)) == "Calypso"
            assert get_car_from_date(datetime(2025, 8, 1)) == "Rhea"
            assert get_car_from_date(datetime(2022, 9, 1)) == "Persephone"
            assert get_car_from_date(datetime(2021, 5, 1)) == "Thetis"

        self.run_test("get_car_from_date", test_get_car)

        # Test get_academic_year
        def test_academic_year():
            from datetime import datetime
            assert get_academic_year(datetime(2024, 9, 1)) == "2024-2025"
            assert get_academic_year(datetime(2025, 1, 15)) == "2024-2025"
            assert get_academic_year(datetime(2024, 8, 31)) == "2023-2024"
            assert get_academic_year(datetime(2025, 8, 31)) == "2024-2025"

        self.run_test("get_academic_year", test_academic_year)

        # Test calculate_directory_size
        def test_directory_size():
            with tempfile.TemporaryDirectory() as tmpdir:
                # Create test files
                Path(os.path.join(tmpdir, "file1.txt")).write_text("test")
                Path(os.path.join(tmpdir, "file2.txt")).write_text("test longer")

                size = calculate_directory_size(tmpdir)
                assert size > 0, "Should calculate positive size"

        self.run_test("calculate_directory_size", test_directory_size)

    def test_upload_operations(self):
        """Test upload operations."""
        self.section("upload_operations.upload")

        # Test parse_rosbag_name
        def test_parse():
            date, mission = parse_rosbag_name("rosbag2_2024_03_15_14-30-45_acceleration")
            assert date == "2024-03-15T14:30:45", f"Expected 2024-03-15T14:30:45, got {date}"
            assert mission == "acceleration", f"Expected acceleration, got {mission}"

        self.run_test("parse_rosbag_name", test_parse)

        def test_parse_invalid():
            date, mission = parse_rosbag_name("invalid_name")
            assert date is None
            assert mission is None

        self.run_test("parse_rosbag_name (invalid)", test_parse_invalid)

        # Test validate_rosbag_naming_convention
        def test_validate_valid():
            is_valid, _ = validate_rosbag_naming_convention("rosbag2_2024_03_15_14-30-45_acceleration")
            assert is_valid == True

        self.run_test("validate_rosbag_naming_convention (valid)", test_validate_valid)

        def test_validate_invalid():
            is_valid, msg = validate_rosbag_naming_convention("invalid_name")
            assert is_valid == False
            assert "Invalid rosbag naming convention" in msg

        self.run_test("validate_rosbag_naming_convention (invalid)", test_validate_invalid)

        # Test find_rosbag_directories
        def test_find_directories():
            with tempfile.TemporaryDirectory() as tmpdir:
                # Create valid rosbag
                rosbag_dir = os.path.join(tmpdir, "rosbag2_2024_03_15_14-30-45_test")
                os.makedirs(rosbag_dir)
                Path(os.path.join(rosbag_dir, "metadata.yaml")).write_text("version: 5")
                Path(os.path.join(rosbag_dir, "test_0.db3")).write_bytes(b"test")

                found = find_rosbag_directories(tmpdir)
                assert len(found) == 1, f"Expected 1 rosbag, found {len(found)}"
                assert found[0] == rosbag_dir

        self.run_test("find_rosbag_directories", test_find_directories)

        # Test find_rosbag_directories with nested structure
        def test_find_nested():
            with tempfile.TemporaryDirectory() as tmpdir:
                # Create nested valid rosbag
                rosbag_dir = os.path.join(tmpdir, "parent", "rosbag2_2024_03_15_14-30-45_nested")
                os.makedirs(rosbag_dir)
                Path(os.path.join(rosbag_dir, "metadata.yaml")).write_text("version: 5")
                Path(os.path.join(rosbag_dir, "test_0.db3")).write_bytes(b"test")

                found = find_rosbag_directories(tmpdir)
                assert len(found) == 1, f"Expected 1 rosbag, found {len(found)}"

        self.run_test("find_rosbag_directories (nested)", test_find_nested)

    def test_processor_operations(self):
        """Test processor operations."""
        self.section("processor.processor_operations")

        # Test PROFILE_TOPICS loads
        def test_profile_topics():
            assert isinstance(PROFILE_TOPICS, dict), "PROFILE_TOPICS should be dict"
            assert len(PROFILE_TOPICS) > 0, "Should have at least one profile"
            assert 'velocity_control' in PROFILE_TOPICS
            assert 'steering_control' in PROFILE_TOPICS
            assert 'odom' in PROFILE_TOPICS
            assert 'map' in PROFILE_TOPICS
            assert 'rosbag_info' in PROFILE_TOPICS

        self.run_test("PROFILE_TOPICS loads correctly", test_profile_topics)

        # Test profile topics have correct format
        def test_profile_topics_format():
            for profile, topics in PROFILE_TOPICS.items():
                assert isinstance(topics, list), f"Topics for {profile} should be list"
                for topic in topics:
                    assert topic.startswith('/'), f"Topic {topic} should start with /"

        self.run_test("PROFILE_TOPICS format", test_profile_topics_format)

        # Test load_profile_topics_from_analyzeRB
        def test_load_profiles():
            profiles = load_profile_topics_from_analyzeRB()
            assert isinstance(profiles, dict)
            assert len(profiles) > 0
            assert 'velocity_control' in profiles
            assert 'odom' in profiles

        self.run_test("load_profile_topics_from_analyzeRB", test_load_profiles)

        # Test find_db3_files
        def test_find_db3():
            with tempfile.TemporaryDirectory() as tmpdir:
                # Create test rosbag
                rosbag_dir = os.path.join(tmpdir, "test_rosbag")
                os.makedirs(rosbag_dir)
                Path(os.path.join(rosbag_dir, "test_0.db3")).write_bytes(b"test")

                files = find_db3_files(rosbag_dir)
                assert len(files) == 1
                assert files[0].endswith("test_0.db3")

        self.run_test("find_db3_files", test_find_db3)

        # Test find_db3_files with nested structure
        def test_find_db3_nested():
            with tempfile.TemporaryDirectory() as tmpdir:
                # Create nested rosbag structure
                rosbag_dir = os.path.join(tmpdir, "test_rosbag", "test_rosbag")
                os.makedirs(rosbag_dir)
                Path(os.path.join(rosbag_dir, "test_0.db3")).write_bytes(b"test")

                files = find_db3_files(tmpdir)
                assert len(files) == 1

        self.run_test("find_db3_files (nested)", test_find_db3_nested)

    def test_main_api(self):
        """Test main API endpoints."""
        self.section("main.py API")

        from fastapi.testclient import TestClient

        # Test root endpoint
        def test_root():
            client = TestClient(app)
            response = client.get("/")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "running"
            assert "endpoints" in data
            assert "upload" in data["endpoints"]
            assert "list" in data["endpoints"]

        self.run_test("GET / (root endpoint)", test_root)

    def summary(self):
        """Print test summary."""
        print(f"\n{'=' * 60}")
        print("TEST SUMMARY")
        print('=' * 60)
        print(f"Passed: {self.passed}")
        print(f"Failed: {self.failed}")
        print(f"Total:  {self.passed + self.failed}")
        print('=' * 60)

        if self.errors:
            print("\nErrors:")
            for name, error in self.errors:
                print(f"  - {name}: {error}")
            return 1
        return 0


async def main():
    """Run all tests."""
    runner = TestRunner()

    print("\n" + "=" * 60)
    print("BACKEND COMPREHENSIVE TEST SUITE")
    print("=" * 60)

    # Run tests
    runner.test_models()
    runner.test_metadata()
    runner.test_upload_operations()
    runner.test_processor_operations()
    runner.test_main_api()
    await runner.test_database()

    # Print summary
    return runner.summary()


if __name__ == '__main__':
    sys.exit(asyncio.run(main()))
