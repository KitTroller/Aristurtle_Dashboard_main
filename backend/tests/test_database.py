"""
Tests for database operations.

Tests CRUD operations, database initialization, and migration logic
for the rosbag database.
"""

import pytest
import sys
import os
import aiosqlite
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import (
    init_database,
    add_rosbag,
    get_all_rosbags,
    get_rosbag_by_id,
    get_rosbag_by_filename,
    delete_rosbag,
    update_rosbag_directory_path,
    update_rosbag_state,
    get_rosbags_by_state,
    get_pending_rosbags_grouped_by_commit,
    update_rosbag_mat_flags,
    reset_rosbag_mat_flags,
    get_rosbags_with_mat,
    get_rosbags_without_mat,
    DATABASE_PATH
)
from models import RosbagMetadata


# ============================================================================
# Database Initialization Tests
# ============================================================================

class TestDatabaseInitialization:
    """Test database creation and schema initialization."""

    @pytest.mark.asyncio
    async def test_init_database_creates_file(self, test_db_path, monkeypatch):
        """Test that init_database creates the database file."""
        import database
        monkeypatch.setattr(database, "DATABASE_PATH", test_db_path)

        # Ensure file doesn't exist
        if os.path.exists(test_db_path):
            os.remove(test_db_path)

        await init_database()

        assert os.path.exists(test_db_path)

    @pytest.mark.asyncio
    async def test_init_database_creates_table(self, clean_database):
        """Test that init_database creates the rosbags table."""
        # clean_database fixture already calls init_database
        # Verify table exists by querying it
        async with aiosqlite.connect(clean_database) as db:
            cursor = await db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='rosbags'"
            )
            result = await cursor.fetchone()

        assert result is not None
        assert result[0] == "rosbags"

    @pytest.mark.asyncio
    async def test_init_database_has_all_columns(self, clean_database):
        """Test that table has all required columns including new ones."""
        async with aiosqlite.connect(clean_database) as db:
            cursor = await db.execute("PRAGMA table_info(rosbags)")
            columns = await cursor.fetchall()

        column_names = [col[1] for col in columns]

        # Check all expected columns exist
        expected_columns = [
            "id", "filename", "git_commit",
            "upload_time", "rosbag_date", "mission_type",
            "car", "academic_year",  # New columns from reorganization
            "total_size", "directory_path",
            "state", "error_message",  # State indicator columns
            "finished_status", "failed",
            "has_odom_mat", "has_velocity_control_mat",
            "has_steering_control_mat", "has_map_mat",
        ]

        for col in expected_columns:
            assert col in column_names, f"Column '{col}' missing from table"

    @pytest.mark.asyncio
    async def test_init_database_has_state_index(self, clean_database):
        """Test that state index is created."""
        async with aiosqlite.connect(clean_database) as db:
            cursor = await db.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_state'"
            )
            result = await cursor.fetchone()

        assert result is not None
        assert result[0] == "idx_state"

    @pytest.mark.asyncio
    async def test_init_database_idempotent(self, test_db_path, monkeypatch):
        """Test that calling init_database multiple times is safe."""
        import database
        monkeypatch.setattr(database, "DATABASE_PATH", test_db_path)

        if os.path.exists(test_db_path):
            os.remove(test_db_path)

        # Call init_database twice
        await init_database()
        await init_database()

        # Should still work without errors
        assert os.path.exists(test_db_path)


# ============================================================================
# Add Rosbag Tests
# ============================================================================

class TestAddRosbag:
    """Test adding rosbags to database."""

    @pytest.mark.asyncio
    async def test_add_rosbag_basic(self, clean_database):
        """Test adding a basic rosbag."""
        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="6f27d48",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path/to/rosbag"
        )

        rosbag_id = await add_rosbag(metadata)

        assert rosbag_id > 0
        assert isinstance(rosbag_id, int)

    @pytest.mark.asyncio
    async def test_add_rosbag_with_all_fields(self, clean_database):
        """Test adding rosbag with all optional fields."""
        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="6f27d4891e01e0c7cb4efa8a4ea37d405a5edfbf",
            upload_time=datetime.now().isoformat(),
            rosbag_date="2025-07-19T14:12:52",
            mission_type="autoX",
            car="Rhea",
            academic_year="2024-2025",
            total_size=1024,
            directory_path="/path/to/rosbag"
        )

        rosbag_id = await add_rosbag(metadata)

        assert rosbag_id > 0

        # Verify data was saved correctly
        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved is not None
        assert retrieved.filename == metadata.filename
        assert retrieved.car == "Rhea"
        assert retrieved.academic_year == "2024-2025"

    @pytest.mark.asyncio
    async def test_add_multiple_rosbags(self, clean_database):
        """Test adding multiple rosbags."""
        ids = []

        for i in range(5):
            metadata = RosbagMetadata(
                filename=f"rosbag_{i}",
                git_commit=f"commit{i}",
                upload_time=datetime.now().isoformat(),
                total_size=1024 * i,
                directory_path=f"/path/{i}"
            )
            rosbag_id = await add_rosbag(metadata)
            ids.append(rosbag_id)

        # All IDs should be unique and sequential
        assert len(ids) == len(set(ids))
        assert all(ids[i] < ids[i+1] for i in range(len(ids)-1))

    @pytest.mark.asyncio
    async def test_add_rosbag_auto_increment_id(self, clean_database):
        """Test that IDs auto-increment."""
        metadata1 = RosbagMetadata(
            filename="rosbag1",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path/1"
        )

        metadata2 = RosbagMetadata(
            filename="rosbag2",
            git_commit="def5678",
            upload_time=datetime.now().isoformat(),
            total_size=2048,
            directory_path="/path/2"
        )

        id1 = await add_rosbag(metadata1)
        id2 = await add_rosbag(metadata2)

        assert id2 == id1 + 1


# ============================================================================
# Get Rosbag Tests
# ============================================================================

class TestGetRosbag:
    """Test retrieving rosbags from database."""

    @pytest.mark.asyncio
    async def test_get_rosbag_by_id_exists(self, clean_database):
        """Test getting rosbag by ID when it exists."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        rosbag_id = await add_rosbag(metadata)
        retrieved = await get_rosbag_by_id(rosbag_id)

        assert retrieved is not None
        assert retrieved.id == rosbag_id
        assert retrieved.filename == "test_rosbag"
        assert retrieved.git_commit == "abc1234"

    @pytest.mark.asyncio
    async def test_get_rosbag_by_id_not_exists(self, clean_database):
        """Test getting rosbag by non-existent ID."""
        retrieved = await get_rosbag_by_id(99999)

        assert retrieved is None

    @pytest.mark.asyncio
    async def test_get_rosbag_by_filename_exists(self, clean_database):
        """Test getting rosbag by filename when it exists."""
        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        await add_rosbag(metadata)
        retrieved = await get_rosbag_by_filename("rosbag2_2025_07_19_14-12-52_autoX")

        assert retrieved is not None
        assert retrieved.filename == "rosbag2_2025_07_19_14-12-52_autoX"

    @pytest.mark.asyncio
    async def test_get_rosbag_by_filename_not_exists(self, clean_database):
        """Test getting rosbag by non-existent filename."""
        retrieved = await get_rosbag_by_filename("nonexistent_rosbag")

        assert retrieved is None

    @pytest.mark.asyncio
    async def test_get_all_rosbags_empty(self, clean_database):
        """Test getting all rosbags when database is empty."""
        rosbags = await get_all_rosbags()

        assert isinstance(rosbags, list)
        assert len(rosbags) == 0

    @pytest.mark.asyncio
    async def test_get_all_rosbags_with_data(self, clean_database):
        """Test getting all rosbags when database has data."""
        # Add multiple rosbags
        for i in range(3):
            metadata = RosbagMetadata(
                filename=f"rosbag_{i}",
                git_commit=f"commit{i}",
                upload_time=datetime.now().isoformat(),
                total_size=1024,
                directory_path=f"/path/{i}"
            )
            await add_rosbag(metadata)

        rosbags = await get_all_rosbags()

        assert len(rosbags) == 3
        assert all(isinstance(r, RosbagMetadata) for r in rosbags)

    @pytest.mark.asyncio
    async def test_get_all_rosbags_returns_all_fields(self, clean_database):
        """Test that get_all_rosbags returns all fields including new ones."""
        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="6f27d48",
            upload_time=datetime.now().isoformat(),
            rosbag_date="2025-07-19T14:12:52",
            mission_type="autoX",
            car="Rhea",
            academic_year="2024-2025",
            total_size=1024,
            directory_path="/path"
        )

        await add_rosbag(metadata)
        rosbags = await get_all_rosbags()

        assert len(rosbags) == 1
        rosbag = rosbags[0]
        assert rosbag.car == "Rhea"
        assert rosbag.academic_year == "2024-2025"
        assert rosbag.mission_type == "autoX"


# ============================================================================
# Update Rosbag Tests
# ============================================================================

class TestUpdateRosbag:
    """Test updating rosbag data."""

    @pytest.mark.asyncio
    async def test_update_directory_path(self, clean_database):
        """Test updating rosbag directory path."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/old/path"
        )

        rosbag_id = await add_rosbag(metadata)

        # Update directory path
        new_path = "/new/path/2024-2025/Rhea/autoX/test_rosbag"
        success = await update_rosbag_directory_path(rosbag_id, new_path)

        assert success is True

        # Verify update
        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.directory_path == new_path

    @pytest.mark.asyncio
    async def test_update_directory_path_nonexistent_id(self, clean_database):
        """Test updating directory path for non-existent rosbag."""
        # This should not raise an error, just return True
        success = await update_rosbag_directory_path(99999, "/new/path")

        assert success is True


# ============================================================================
# Delete Rosbag Tests
# ============================================================================

class TestDeleteRosbag:
    """Test deleting rosbags from database."""

    @pytest.mark.asyncio
    async def test_delete_rosbag_exists(self, clean_database, clean_storage):
        """Test deleting rosbag that exists."""
        import os

        # Create a directory for the rosbag
        rosbag_dir = os.path.join(clean_storage, "test_rosbag")
        os.makedirs(rosbag_dir)

        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path=rosbag_dir
        )

        rosbag_id = await add_rosbag(metadata)

        # Delete rosbag
        success = await delete_rosbag(rosbag_id)

        assert success is True

        # Verify deletion from database
        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved is None

        # Verify directory was deleted
        assert not os.path.exists(rosbag_dir)

    @pytest.mark.asyncio
    async def test_delete_rosbag_not_exists(self, clean_database):
        """Test deleting rosbag that doesn't exist."""
        success = await delete_rosbag(99999)

        # Should return False when rosbag not found
        assert success is False

    @pytest.mark.asyncio
    async def test_delete_rosbag_multiple(self, clean_database, clean_storage):
        """Test deleting multiple rosbags."""
        import os

        ids = []
        for i in range(3):
            rosbag_dir = os.path.join(clean_storage, f"rosbag_{i}")
            os.makedirs(rosbag_dir)

            metadata = RosbagMetadata(
                filename=f"rosbag_{i}",
                git_commit=f"commit{i}",
                upload_time=datetime.now().isoformat(),
                total_size=1024,
                directory_path=rosbag_dir
            )
            rosbag_id = await add_rosbag(metadata)
            ids.append(rosbag_id)

        # Delete all
        for rosbag_id in ids:
            success = await delete_rosbag(rosbag_id)
            assert success is True

        # Verify all deleted
        rosbags = await get_all_rosbags()
        assert len(rosbags) == 0


# ============================================================================
# Database Integrity Tests
# ============================================================================

class TestDatabaseIntegrity:
    """Test database constraints and data integrity."""

    @pytest.mark.asyncio
    async def test_unique_filenames_allowed(self, clean_database):
        """Test that duplicate filenames are allowed (handled at API level)."""
        metadata1 = RosbagMetadata(
            filename="duplicate_name",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path/1"
        )

        metadata2 = RosbagMetadata(
            filename="duplicate_name",
            git_commit="def5678",
            upload_time=datetime.now().isoformat(),
            total_size=2048,
            directory_path="/path/2"
        )

        # Database allows duplicates (API layer prevents them)
        id1 = await add_rosbag(metadata1)
        id2 = await add_rosbag(metadata2)

        assert id1 != id2

    @pytest.mark.asyncio
    async def test_null_optional_fields(self, clean_database):
        """Test that optional fields can be NULL."""
        metadata = RosbagMetadata(
            filename="minimal_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
            # All optional fields omitted
        )

        rosbag_id = await add_rosbag(metadata)
        retrieved = await get_rosbag_by_id(rosbag_id)

        assert retrieved.rosbag_date is None
        assert retrieved.mission_type is None
        assert retrieved.car is None
        assert retrieved.academic_year is None
        assert retrieved.git_commit is None


# ============================================================================
# Edge Cases
# ============================================================================

class TestDatabaseEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_empty_string_fields(self, clean_database):
        """Test handling of empty string fields."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="",  # Empty string
            upload_time=datetime.now().isoformat(),
            total_size=0,  # Zero size
            directory_path=""  # Empty path
        )

        rosbag_id = await add_rosbag(metadata)
        retrieved = await get_rosbag_by_id(rosbag_id)

        assert retrieved.git_commit == ""
        assert retrieved.directory_path == ""
        assert retrieved.total_size == 0

    @pytest.mark.asyncio
    async def test_special_characters_in_filename(self, clean_database):
        """Test handling filenames with special characters."""
        metadata = RosbagMetadata(
            filename="rosbag_with_special_chars_#$%",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        rosbag_id = await add_rosbag(metadata)
        retrieved = await get_rosbag_by_id(rosbag_id)

        assert retrieved.filename == "rosbag_with_special_chars_#$%"


# ============================================================================
# State Management Tests
# ============================================================================

class TestStateManagement:
    """Test state-related database operations."""

    @pytest.mark.asyncio
    async def test_add_rosbag_default_state_pending(self, clean_database):
        """Test that new rosbags have default state 'pending'."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        rosbag_id = await add_rosbag(metadata)
        retrieved = await get_rosbag_by_id(rosbag_id)

        assert retrieved.state == "pending"

    @pytest.mark.asyncio
    async def test_add_rosbag_with_explicit_state(self, clean_database):
        """Test adding rosbag with explicit state."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path",
            state="ready"
        )

        rosbag_id = await add_rosbag(metadata)
        retrieved = await get_rosbag_by_id(rosbag_id)

        assert retrieved.state == "ready"

    @pytest.mark.asyncio
    async def test_update_rosbag_state_to_processing(self, clean_database):
        """Test updating rosbag state to processing with progress."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        rosbag_id = await add_rosbag(metadata)

        success = await update_rosbag_state(
            rosbag_id,
            state="processing"
        )

        assert success is True

        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.state == "processing"

    @pytest.mark.asyncio
    async def test_update_rosbag_state_to_ready(self, clean_database):
        """Test updating rosbag state to ready."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path",
            state="processing"
        )

        rosbag_id = await add_rosbag(metadata)

        success = await update_rosbag_state(rosbag_id, state="ready")

        assert success is True

        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.state == "ready"

    @pytest.mark.asyncio
    async def test_update_rosbag_state_to_failed(self, clean_database):
        """Test updating rosbag state to failed with error message."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        rosbag_id = await add_rosbag(metadata)

        success = await update_rosbag_state(
            rosbag_id,
            state="failed",
            error_message="Failed to build turtle_interfaces"
        )

        assert success is True

        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.state == "failed"
        assert retrieved.error_message == "Failed to build turtle_interfaces"

    @pytest.mark.asyncio
    async def test_update_rosbag_state_nonexistent(self, clean_database):
        """Test updating state for non-existent rosbag."""
        success = await update_rosbag_state(99999, state="ready")

        assert success is False

    @pytest.mark.asyncio
    async def test_get_rosbags_by_state_pending(self, clean_database):
        """Test getting all rosbags with pending state."""
        # Add rosbags with different states
        for state in ["pending", "pending", "processing", "ready", "failed"]:
            metadata = RosbagMetadata(
                filename=f"rosbag_{state}_{id(state)}",
                git_commit="abc1234",
                upload_time=datetime.now().isoformat(),
                total_size=1024,
                directory_path=f"/path/{state}",
                state=state
            )
            await add_rosbag(metadata)

        pending = await get_rosbags_by_state("pending")

        assert len(pending) == 2
        assert all(r.state == "pending" for r in pending)

    @pytest.mark.asyncio
    async def test_get_rosbags_by_state_empty(self, clean_database):
        """Test getting rosbags by state when none match."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path",
            state="ready"
        )
        await add_rosbag(metadata)

        pending = await get_rosbags_by_state("pending")

        assert len(pending) == 0

    @pytest.mark.asyncio
    async def test_get_pending_rosbags_grouped_by_commit(self, clean_database):
        """Test grouping pending rosbags by git commit."""
        # Add rosbags with different commits
        commits = ["abc1234", "abc1234", "def5678", "ghi9012"]

        for i, commit in enumerate(commits):
            metadata = RosbagMetadata(
                filename=f"rosbag_{i}",
                git_commit=commit + "0" * (40 - len(commit)),
                upload_time=datetime.now().isoformat(),
                total_size=1024,
                directory_path=f"/path/{i}",
                state="pending"
            )
            await add_rosbag(metadata)

        # Add one ready rosbag (should not be included)
        ready_metadata = RosbagMetadata(
            filename="ready_rosbag",
            git_commit="xyz0000",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path/ready",
            state="ready"
        )
        await add_rosbag(ready_metadata)

        grouped = await get_pending_rosbags_grouped_by_commit()

        # Should have 3 groups (abc1234, def5678, ghi9012)
        assert len(grouped) == 3

        # abc1234 should have 2 rosbags
        abc_key = [k for k in grouped.keys() if k.startswith("abc1234")][0]
        assert len(grouped[abc_key]) == 2

    @pytest.mark.asyncio
    async def test_state_transition_full_cycle(self, clean_database):
        """Test full state transition cycle: pending -> processing -> ready."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        rosbag_id = await add_rosbag(metadata)

        # Verify initial state
        rosbag = await get_rosbag_by_id(rosbag_id)
        assert rosbag.state == "pending"

        # Transition to processing
        await update_rosbag_state(rosbag_id, "processing")
        rosbag = await get_rosbag_by_id(rosbag_id)
        assert rosbag.state == "processing"


        # Update progress
        await update_rosbag_state(rosbag_id, "processing")
        rosbag = await get_rosbag_by_id(rosbag_id)


        # Complete processing
        await update_rosbag_state(rosbag_id, "ready")
        rosbag = await get_rosbag_by_id(rosbag_id)
        assert rosbag.state == "ready"


# ============================================================================
# Mat File Tracking Tests
# ============================================================================

class TestMatFileTracking:
    """Test mat file flag operations."""

    @pytest.mark.asyncio
    async def test_new_rosbag_has_false_mat_flags(self, clean_database):
        """Test that new rosbags default to False for all mat flags."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path"
        )

        rosbag_id = await add_rosbag(metadata)
        retrieved = await get_rosbag_by_id(rosbag_id)

        assert retrieved.has_odom_mat is False
        assert retrieved.has_velocity_control_mat is False
        assert retrieved.has_steering_control_mat is False
        assert retrieved.has_map_mat is False

    @pytest.mark.asyncio
    async def test_update_mat_flags_with_files(self, clean_database, tmp_path):
        """Test updating mat flags when .mat files exist on disk."""
        rosbag_dir = tmp_path / "test_rosbag"
        rosbag_dir.mkdir()

        # Create some mat files
        (rosbag_dir / "odom.mat").write_bytes(b"fake")
        (rosbag_dir / "map.mat").write_bytes(b"fake")

        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path=str(rosbag_dir)
        )

        rosbag_id = await add_rosbag(metadata)
        await update_rosbag_mat_flags(rosbag_id, str(rosbag_dir))

        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.has_odom_mat is True
        assert retrieved.has_velocity_control_mat is False
        assert retrieved.has_steering_control_mat is False
        assert retrieved.has_map_mat is True

    @pytest.mark.asyncio
    async def test_update_mat_flags_no_files(self, clean_database, tmp_path):
        """Test updating mat flags when no .mat files exist."""
        rosbag_dir = tmp_path / "test_rosbag"
        rosbag_dir.mkdir()

        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path=str(rosbag_dir)
        )

        rosbag_id = await add_rosbag(metadata)
        await update_rosbag_mat_flags(rosbag_id, str(rosbag_dir))

        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.has_odom_mat is False
        assert retrieved.has_velocity_control_mat is False
        assert retrieved.has_steering_control_mat is False
        assert retrieved.has_map_mat is False

    @pytest.mark.asyncio
    async def test_reset_mat_flags(self, clean_database, tmp_path):
        """Test resetting mat flags to False."""
        rosbag_dir = tmp_path / "test_rosbag"
        rosbag_dir.mkdir()
        (rosbag_dir / "odom.mat").write_bytes(b"fake")
        (rosbag_dir / "map.mat").write_bytes(b"fake")

        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path=str(rosbag_dir)
        )

        rosbag_id = await add_rosbag(metadata)

        # Set flags
        await update_rosbag_mat_flags(rosbag_id, str(rosbag_dir))
        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.has_odom_mat is True

        # Reset flags
        await reset_rosbag_mat_flags(rosbag_id)
        retrieved = await get_rosbag_by_id(rosbag_id)
        assert retrieved.has_odom_mat is False
        assert retrieved.has_map_mat is False


# ============================================================================
# Mat File Query Tests
# ============================================================================

class TestMatFileQueries:
    """Test querying rosbags by mat file status."""

    async def _create_rosbag_with_mats(self, clean_database, filename, has_odom, has_map,
                                        has_vc, has_sc):
        """Helper to create a ready rosbag with specific mat flags."""
        metadata = RosbagMetadata(
            filename=filename,
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path=f"/path/{filename}",
            state="ready",
            has_odom_mat=has_odom,
            has_velocity_control_mat=has_vc,
            has_steering_control_mat=has_sc,
            has_map_mat=has_map,
        )
        return await add_rosbag(metadata)

    @pytest.mark.asyncio
    async def test_get_rosbags_with_mat_single(self, clean_database):
        """Test querying rosbags that have a specific mat file."""
        await self._create_rosbag_with_mats(clean_database, "rb1", True, True, False, False)
        await self._create_rosbag_with_mats(clean_database, "rb2", False, True, False, False)
        await self._create_rosbag_with_mats(clean_database, "rb3", True, False, False, False)

        results = await get_rosbags_with_mat(["odom"])
        filenames = [r.filename for r in results]
        assert "rb1" in filenames
        assert "rb3" in filenames
        assert "rb2" not in filenames

    @pytest.mark.asyncio
    async def test_get_rosbags_with_mat_multiple_and(self, clean_database):
        """Test that with-mat uses AND logic (all must be present)."""
        await self._create_rosbag_with_mats(clean_database, "rb1", True, True, False, False)
        await self._create_rosbag_with_mats(clean_database, "rb2", True, False, False, False)

        results = await get_rosbags_with_mat(["odom", "map"])
        filenames = [r.filename for r in results]
        assert "rb1" in filenames
        assert "rb2" not in filenames  # has odom but not map

    @pytest.mark.asyncio
    async def test_get_rosbags_without_mat_single(self, clean_database):
        """Test querying rosbags missing a specific mat file."""
        await self._create_rosbag_with_mats(clean_database, "rb1", True, True, False, False)
        await self._create_rosbag_with_mats(clean_database, "rb2", False, True, False, False)

        results = await get_rosbags_without_mat(["odom"])
        filenames = [r.filename for r in results]
        assert "rb2" in filenames
        assert "rb1" not in filenames

    @pytest.mark.asyncio
    async def test_get_rosbags_without_mat_multiple_or(self, clean_database):
        """Test that without-mat uses OR logic (missing any)."""
        await self._create_rosbag_with_mats(clean_database, "rb1", True, True, True, True)
        await self._create_rosbag_with_mats(clean_database, "rb2", True, False, True, True)
        await self._create_rosbag_with_mats(clean_database, "rb3", False, False, False, False)

        results = await get_rosbags_without_mat(["odom", "map"])
        filenames = [r.filename for r in results]
        assert "rb2" in filenames  # missing map
        assert "rb3" in filenames  # missing both
        assert "rb1" not in filenames  # has both

    @pytest.mark.asyncio
    async def test_mat_queries_only_ready_state(self, clean_database):
        """Test that mat queries only return rosbags in 'ready' state."""
        # Create a pending rosbag with odom mat flag set
        metadata = RosbagMetadata(
            filename="pending_rb",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1024,
            directory_path="/path/pending",
            state="pending",
            has_odom_mat=True,
        )
        await add_rosbag(metadata)

        results = await get_rosbags_with_mat(["odom"])
        assert len(results) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
