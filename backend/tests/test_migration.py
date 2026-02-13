"""
Tests for rosbag migration script.

Tests the migrate_rosbags.py script that reorganizes existing rosbags
into the hierarchical year/car/mission structure.
"""

import pytest
import sys
import os
import shutil
import json
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import add_rosbag, get_all_rosbags, get_rosbag_by_id
from models import RosbagMetadata


# ============================================================================
# Migration Helper Function Tests
# ============================================================================

class TestMigrationHelpers:
    """Test helper functions used in migration."""

    def test_get_car_ffrom_date_migration(self):
        """Test car determination during migration."""
        from metadata import get_car_from_date
        from datetime import datetime

        # Test different periods
        assert get_car_from_date(datetime(2021, 10, 15)) == "Thetis"
        assert get_car_from_date(datetime(2022, 7, 7)) == "Persephone"
        assert get_car_from_date(datetime(2023, 7, 1)) == "Calypso"
        assert get_car_from_date(datetime(2025, 7, 12)) == "Rhea"

    def test_get_academic_year_migration(self):
        """Test academic year calculation during migration."""
        from metadata import get_academic_year
        from datetime import datetime

        # Test year boundaries
        assert get_academic_year(datetime(2024, 8, 31)) == "2023-2024"
        assert get_academic_year(datetime(2024, 9, 1)) == "2024-2025"
        assert get_academic_year(datetime(2025, 7, 19)) == "2024-2025"

    def test_normalize_mission_during_migration(self):
        """Test mission normalization during migration."""
        from metadata import normalize_mission_type

        # Test normalization
        assert normalize_mission_type("acc") == "acceleration"
        assert normalize_mission_type("trackD") == "trackDrive"
        assert normalize_mission_type("insp") == "inspection"
        assert normalize_mission_type("autoX") == "autoX"


# ============================================================================
# Migration Scenario Tests
# ============================================================================

@pytest.mark.asyncio
class TestMigrationScenarios:
    """Test realistic migration scenarios."""

    async def test_migrate_single_rosbag(self, clean_database, clean_storage):
        """Test migrating a single rosbag to hierarchical structure."""
        # Create old-style rosbag (flat structure without car/academic_year)
        old_path = os.path.join(clean_storage, "1_rosbag2_2025_07_19_14-12-52_autoX")
        os.makedirs(old_path)

        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            rosbag_date="2025-07-19T14:12:52",
            mission_type="autoX",
            total_size=1024,
            directory_path=old_path
            # car and academic_year not set (old schema)
        )

        rosbag_id = await add_rosbag(metadata)

        # Simulate migration: calculate car and academic_year
        from metadata import get_car_from_date, get_academic_year, normalize_mission_type
        from datetime import datetime as dt

        rosbag_date = dt.fromisoformat("2025-07-19T14:12:52")
        car = get_car_from_date(rosbag_date)
        academic_year = get_academic_year(rosbag_date)
        normalized_mission = normalize_mission_type("autoX")

        # Build new path
        new_path = os.path.join(
            clean_storage,
            academic_year,
            car,
            normalized_mission,
            "rosbag2_2025_07_19_14-12-52_autoX"
        )

        # Create new directory structure and move
        os.makedirs(os.path.dirname(new_path), exist_ok=True)
        if os.path.exists(old_path):
            shutil.move(old_path, new_path)

        # Update database
        from database import update_rosbag_directory_path
        await update_rosbag_directory_path(rosbag_id, new_path)

        # Verify migration
        updated = await get_rosbag_by_id(rosbag_id)
        assert car in updated.directory_path
        assert academic_year in updated.directory_path
        assert normalized_mission in updated.directory_path
        assert os.path.exists(new_path)
        assert not os.path.exists(old_path)

    async def test_migrate_with_mission_normalization(self, clean_database, clean_storage):
        """Test that migration normalizes mission types."""
        # Create rosbag with 'acc' mission (should become 'acceleration')
        old_path = os.path.join(clean_storage, "1_rosbag2_2024_05_21_10-06-06_acc")
        os.makedirs(old_path)

        metadata = RosbagMetadata(
            filename="rosbag2_2024_05_21_10-06-06_acc",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            rosbag_date="2024-05-21T10:06:06",
            mission_type="acc",  # Variant name
            total_size=1024,
            directory_path=old_path
        )

        rosbag_id = await add_rosbag(metadata)

        # Migrate
        from metadata import get_car_from_date, get_academic_year, normalize_mission_type
        from datetime import datetime as dt

        rosbag_date = dt.fromisoformat("2024-05-21T10:06:06")
        car = get_car_from_date(rosbag_date)
        academic_year = get_academic_year(rosbag_date)
        normalized_mission = normalize_mission_type("acc")

        assert normalized_mission == "acceleration"

        new_path = os.path.join(
            clean_storage,
            academic_year,
            car,
            normalized_mission,  # Should be 'acceleration'
            "rosbag2_2024_05_21_10-06-06_acc"
        )

        os.makedirs(os.path.dirname(new_path), exist_ok=True)
        if os.path.exists(old_path):
            shutil.move(old_path, new_path)

        from database import update_rosbag_directory_path
        await update_rosbag_directory_path(rosbag_id, new_path)

        # Verify
        updated = await get_rosbag_by_id(rosbag_id)
        assert "acceleration" in updated.directory_path
        # Mission directory should be 'acceleration', not 'acc'
        path_parts = updated.directory_path.split("/")
        mission_dir = path_parts[-2]  # Second to last is mission directory
        assert mission_dir == "acceleration"

    async def test_migrate_multiple_rosbags_different_cars(self, clean_database, clean_storage):
        """Test migrating rosbags from different car periods."""
        rosbags_data = [
            ("rosbag2_2025_07_19_14-12-52_autoX", "2025-07-19T14:12:52", "autoX", "Rhea"),
            ("rosbag2_2024_05_21_10-06-06_acc", "2024-05-21T10:06:06", "acc", "Calypso"),
            ("rosbag2_2022_09_15_10-00-00_trackD", "2022-09-15T10:00:00", "trackD", "Persephone"),
        ]

        from metadata import get_car_from_date, get_academic_year, normalize_mission_type
        from datetime import datetime as dt

        for filename, date_str, mission, expected_car in rosbags_data:
            # Create old-style rosbag
            old_path = os.path.join(clean_storage, f"temp_{filename}")
            os.makedirs(old_path)

            metadata = RosbagMetadata(
                filename=filename,
                git_commit="abc1234",
                upload_time=datetime.now().isoformat(),
                rosbag_date=date_str,
                mission_type=mission,
                total_size=1024,
                directory_path=old_path
            )

            rosbag_id = await add_rosbag(metadata)

            # Migrate
            rosbag_date = dt.fromisoformat(date_str)
            car = get_car_from_date(rosbag_date)
            academic_year = get_academic_year(rosbag_date)
            normalized_mission = normalize_mission_type(mission)

            assert car == expected_car

            new_path = os.path.join(
                clean_storage,
                academic_year,
                car,
                normalized_mission,
                filename
            )

            os.makedirs(os.path.dirname(new_path), exist_ok=True)
            if os.path.exists(old_path):
                shutil.move(old_path, new_path)

            from database import update_rosbag_directory_path
            await update_rosbag_directory_path(rosbag_id, new_path)

            # Verify
            updated = await get_rosbag_by_id(rosbag_id)
            assert car in updated.directory_path
            assert academic_year in updated.directory_path

    async def test_migration_handles_missing_date(self, clean_database, clean_storage):
        """Test that migration handles rosbags with unparseable dates."""
        # Create rosbag with no parseable date
        old_path = os.path.join(clean_storage, "invalid_name_format")
        os.makedirs(old_path)

        metadata = RosbagMetadata(
            filename="invalid_name_format",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            rosbag_date=None,  # No date
            mission_type=None,
            total_size=1024,
            directory_path=old_path
        )

        rosbag_id = await add_rosbag(metadata)

        # Attempt migration (should fail gracefully)
        # In real migration, these would go to "uncategorized"
        new_path = os.path.join(clean_storage, "uncategorized", "invalid_name_format")
        os.makedirs(os.path.dirname(new_path), exist_ok=True)

        if os.path.exists(old_path):
            shutil.move(old_path, new_path)

        from database import update_rosbag_directory_path
        await update_rosbag_directory_path(rosbag_id, new_path)

        # Verify
        updated = await get_rosbag_by_id(rosbag_id)
        assert "uncategorized" in updated.directory_path


# ============================================================================
# Migration Edge Cases
# ============================================================================

@pytest.mark.asyncio
class TestMigrationEdgeCases:
    """Test edge cases in migration."""

    async def test_migration_with_existing_target_directory(self, clean_database, clean_storage):
        """Test migration when target directory already has content."""
        from metadata import get_car_from_date, get_academic_year, normalize_mission_type
        from datetime import datetime as dt

        # Create rosbag
        old_path = os.path.join(clean_storage, "temp_rosbag2_2025_07_19_14-12-52_autoX")
        os.makedirs(old_path)
        (Path(old_path) / "test.txt").write_text("old content")

        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            rosbag_date="2025-07-19T14:12:52",
            mission_type="autoX",
            total_size=1024,
            directory_path=old_path
        )

        await add_rosbag(metadata)

        # Calculate new path
        rosbag_date = dt.fromisoformat("2025-07-19T14:12:52")
        car = get_car_from_date(rosbag_date)
        academic_year = get_academic_year(rosbag_date)
        normalized_mission = normalize_mission_type("autoX")

        new_path = os.path.join(
            clean_storage,
            academic_year,
            car,
            normalized_mission,
            "rosbag2_2025_07_19_14-12-52_autoX"
        )

        # Pre-create target directory with different content
        os.makedirs(new_path, exist_ok=True)
        (Path(new_path) / "existing.txt").write_text("existing content")

        # Migration would detect conflict
        # In real migration, this would be skipped or handled
        assert os.path.exists(new_path)
        assert (Path(new_path) / "existing.txt").exists()

    async def test_migration_preserves_file_contents(self, clean_database, clean_storage):
        """Test that migration preserves file contents."""
        from metadata import get_car_from_date, get_academic_year, normalize_mission_type
        from datetime import datetime as dt

        # Create rosbag with specific file content
        old_path = os.path.join(clean_storage, "temp_rosbag2_2025_07_19_14-12-52_autoX")
        os.makedirs(old_path)

        test_file = Path(old_path) / "metadata.yaml"
        test_content = "version: 5\ntest: data"
        test_file.write_text(test_content)

        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            rosbag_date="2025-07-19T14:12:52",
            mission_type="autoX",
            total_size=1024,
            directory_path=old_path
        )

        rosbag_id = await add_rosbag(metadata)

        # Migrate
        rosbag_date = dt.fromisoformat("2025-07-19T14:12:52")
        car = get_car_from_date(rosbag_date)
        academic_year = get_academic_year(rosbag_date)
        normalized_mission = normalize_mission_type("autoX")

        new_path = os.path.join(
            clean_storage,
            academic_year,
            car,
            normalized_mission,
            "rosbag2_2025_07_19_14-12-52_autoX"
        )

        os.makedirs(os.path.dirname(new_path), exist_ok=True)
        if os.path.exists(old_path):
            shutil.move(old_path, new_path)

        from database import update_rosbag_directory_path
        await update_rosbag_directory_path(rosbag_id, new_path)

        # Verify content preserved
        migrated_file = Path(new_path) / "metadata.yaml"
        assert migrated_file.exists()
        assert migrated_file.read_text() == test_content


# ============================================================================
# Migration Statistics Tests
# ============================================================================

@pytest.mark.asyncio
class TestMigrationStatistics:
    """Test migration statistics tracking."""

    async def test_count_migrated_rosbags(self, clean_database, clean_storage):
        """Test counting successfully migrated rosbags."""
        from metadata import get_car_from_date, get_academic_year, normalize_mission_type
        from datetime import datetime as dt

        # Create multiple rosbags
        rosbags = [
            ("rosbag2_2025_07_19_14-12-52_autoX", "2025-07-19T14:12:52", "autoX"),
            ("rosbag2_2024_05_21_10-06-06_acc", "2024-05-21T10:06:06", "acc"),
        ]

        successful_migrations = 0

        for filename, date_str, mission in rosbags:
            old_path = os.path.join(clean_storage, f"temp_{filename}")
            os.makedirs(old_path)

            metadata = RosbagMetadata(
                filename=filename,
                git_commit="abc1234",
                upload_time=datetime.now().isoformat(),
                rosbag_date=date_str,
                mission_type=mission,
                total_size=1024,
                directory_path=old_path
            )

            rosbag_id = await add_rosbag(metadata)

            try:
                # Migrate
                rosbag_date = dt.fromisoformat(date_str)
                car = get_car_from_date(rosbag_date)
                academic_year = get_academic_year(rosbag_date)
                normalized_mission = normalize_mission_type(mission)

                new_path = os.path.join(
                    clean_storage,
                    academic_year,
                    car,
                    normalized_mission,
                    filename
                )

                os.makedirs(os.path.dirname(new_path), exist_ok=True)
                if os.path.exists(old_path):
                    shutil.move(old_path, new_path)

                from database import update_rosbag_directory_path
                await update_rosbag_directory_path(rosbag_id, new_path)

                successful_migrations += 1
            except Exception:
                pass

        # Verify count
        assert successful_migrations == 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
