"""
Tests for Pydantic models.

Tests data validation, serialization, and deserialization of models used
throughout the application.
"""

import pytest
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import (
    RosbagMetadata,
    RosbagUploadResponse,
    UploadFailure,
    BulkUploadResponse,
    RosbagState
)


# ============================================================================
# RosbagMetadata Model Tests
# ============================================================================

class TestRosbagMetadataModel:
    """Test RosbagMetadata Pydantic model."""

    def test_create_complete_metadata(self):
        """Test creating metadata with all fields."""
        metadata = RosbagMetadata(
            id=1,
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="6f27d4891e01e0c7cb4efa8a4ea37d405a5edfbf",
            upload_time="2025-07-19T14:15:00",
            rosbag_date="2025-07-19T14:12:52",
            mission_type="autoX",
            car="Rhea",
            academic_year="2024-2025",
            total_size=1024,
            directory_path="/path/to/rosbag",
            description="Test rosbag"
        )

        assert metadata.id == 1
        assert metadata.filename == "rosbag2_2025_07_19_14-12-52_autoX"
        assert metadata.git_commit == "6f27d4891e01e0c7cb4efa8a4ea37d405a5edfbf"
        assert metadata.upload_time == "2025-07-19T14:15:00"
        assert metadata.rosbag_date == "2025-07-19T14:12:52"
        assert metadata.mission_type == "autoX"
        assert metadata.car == "Rhea"
        assert metadata.academic_year == "2024-2025"
        assert metadata.total_size == 1024
        assert metadata.directory_path == "/path/to/rosbag"
        assert metadata.description == "Test rosbag"

    def test_create_minimal_metadata(self):
        """Test creating metadata with only required fields."""
        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="6f27d48",
            upload_time="2025-07-19T14:15:00",
            total_size=1024,
            directory_path="/path/to/rosbag"
        )

        assert metadata.filename == "rosbag2_2025_07_19_14-12-52_autoX"
        assert metadata.git_commit == "6f27d48"
        assert metadata.id is None
        assert metadata.rosbag_date is None
        assert metadata.mission_type is None
        assert metadata.car is None
        assert metadata.academic_year is None
        assert metadata.description is None

    def test_metadata_serialization(self):
        """Test serializing metadata to dict."""
        metadata = RosbagMetadata(
            id=1,
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=2048,
            directory_path="/path/to/rosbag"
        )

        data = metadata.model_dump()

        assert isinstance(data, dict)
        assert data["id"] == 1
        assert data["filename"] == "test_rosbag"
        assert data["git_commit"] == "abc1234"
        assert data["total_size"] == 2048

    def test_metadata_deserialization(self):
        """Test creating metadata from dict."""
        data = {
            "id": 1,
            "filename": "rosbag2_2025_07_19_14-12-52_autoX",
            "git_commit": "6f27d48",
            "upload_time": "2025-07-19T14:15:00",
            "total_size": 1024,
            "directory_path": "/path/to/rosbag"
        }

        metadata = RosbagMetadata(**data)

        assert metadata.id == 1
        assert metadata.filename == "rosbag2_2025_07_19_14-12-52_autoX"
        assert metadata.git_commit == "6f27d48"

    def test_metadata_with_all_car_types(self):
        """Test metadata with different car values."""
        cars = ["Thetis", "Persephone", "Calypso", "Rhea"]

        for car in cars:
            metadata = RosbagMetadata(
                filename="test_rosbag",
                git_commit="abc1234",
                upload_time="2025-07-19T14:15:00",
                total_size=1024,
                directory_path="/path",
                car=car
            )
            assert metadata.car == car

    def test_metadata_with_all_mission_types(self):
        """Test metadata with different mission types."""
        missions = ["autoX", "acceleration", "trackDrive", "inspection", "skidpad", "ebstest", "manual_mission"]

        for mission in missions:
            metadata = RosbagMetadata(
                filename="test_rosbag",
                git_commit="abc1234",
                upload_time="2025-07-19T14:15:00",
                total_size=1024,
                directory_path="/path",
                mission_type=mission
            )
            assert metadata.mission_type == mission

    def test_metadata_with_zero_size(self):
        """Test metadata with zero total_size."""
        metadata = RosbagMetadata(
            filename="empty_rosbag",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=0,
            directory_path="/path"
        )

        assert metadata.total_size == 0

    def test_metadata_with_large_size(self):
        """Test metadata with very large size."""
        large_size = 10 * 1024 * 1024 * 1024  # 10 GB

        metadata = RosbagMetadata(
            filename="large_rosbag",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=large_size,
            directory_path="/path"
        )

        assert metadata.total_size == large_size


# ============================================================================
# RosbagUploadResponse Model Tests
# ============================================================================

class TestRosbagUploadResponseModel:
    """Test RosbagUploadResponse Pydantic model."""

    def test_create_upload_response(self):
        """Test creating upload response."""
        response = RosbagUploadResponse(
            id=1,
            message="Rosbag directory uploaded successfully",
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="6f27d48"
        )

        assert response.id == 1
        assert response.message == "Rosbag directory uploaded successfully"
        assert response.filename == "rosbag2_2025_07_19_14-12-52_autoX"
        assert response.git_commit == "6f27d48"

    def test_upload_response_serialization(self):
        """Test serializing upload response to dict."""
        response = RosbagUploadResponse(
            id=1,
            message="Success",
            filename="test_rosbag",
            git_commit="abc1234"
        )

        data = response.model_dump()

        assert isinstance(data, dict)
        assert data["id"] == 1
        assert data["message"] == "Success"
        assert data["filename"] == "test_rosbag"
        assert data["git_commit"] == "abc1234"

    def test_upload_response_json_serialization(self):
        """Test JSON serialization of upload response."""
        response = RosbagUploadResponse(
            id=1,
            message="Success",
            filename="test_rosbag",
            git_commit="abc1234"
        )

        json_str = response.model_dump_json()

        assert isinstance(json_str, str)
        assert '"id":1' in json_str or '"id": 1' in json_str
        assert '"filename"' in json_str

    def test_upload_response_with_unknown_commit(self):
        """Test upload response with unknown git commit."""
        response = RosbagUploadResponse(
            id=1,
            message="Success",
            filename="test_rosbag",
            git_commit="unknown"
        )

        assert response.git_commit == "unknown"


# ============================================================================
# UploadFailure Model Tests
# ============================================================================

class TestUploadFailureModel:
    """Test UploadFailure Pydantic model."""

    def test_create_upload_failure(self):
        """Test creating upload failure."""
        failure = UploadFailure(
            filename="invalid_rosbag",
            error="Missing metadata.yaml"
        )

        assert failure.filename == "invalid_rosbag"
        assert failure.error == "Missing metadata.yaml"

    def test_upload_failure_serialization(self):
        """Test serializing upload failure to dict."""
        failure = UploadFailure(
            filename="bad_rosbag",
            error="Invalid format"
        )

        data = failure.model_dump()

        assert isinstance(data, dict)
        assert data["filename"] == "bad_rosbag"
        assert data["error"] == "Invalid format"

    def test_upload_failure_with_long_error(self):
        """Test failure with long error message."""
        long_error = "This is a very long error message " * 10

        failure = UploadFailure(
            filename="test_rosbag",
            error=long_error
        )

        assert failure.error == long_error

    def test_upload_failure_with_duplicate_error(self):
        """Test failure with duplicate error."""
        failure = UploadFailure(
            filename="duplicate_rosbag",
            error="Duplicate rosbag: 'duplicate_rosbag' already exists (ID: 5, uploaded: 2025-07-19T12:00:00)"
        )

        assert "Duplicate rosbag" in failure.error
        assert "ID: 5" in failure.error


# ============================================================================
# BulkUploadResponse Model Tests
# ============================================================================

class TestBulkUploadResponseModel:
    """Test BulkUploadResponse Pydantic model."""

    def test_create_bulk_response_all_success(self):
        """Test bulk response with all successes."""
        successes = [
            RosbagUploadResponse(id=1, message="Success", filename="rosbag1", git_commit="abc1234"),
            RosbagUploadResponse(id=2, message="Success", filename="rosbag2", git_commit="def5678"),
        ]

        response = BulkUploadResponse(
            total=2,
            successful=2,
            failed=0,
            successes=successes,
            failures=[]
        )

        assert response.total == 2
        assert response.successful == 2
        assert response.failed == 0
        assert len(response.successes) == 2
        assert len(response.failures) == 0

    def test_create_bulk_response_all_failures(self):
        """Test bulk response with all failures."""
        failures = [
            UploadFailure(filename="bad1", error="Missing metadata.yaml"),
            UploadFailure(filename="bad2", error="Invalid format"),
        ]

        response = BulkUploadResponse(
            total=2,
            successful=0,
            failed=2,
            successes=[],
            failures=failures
        )

        assert response.total == 2
        assert response.successful == 0
        assert response.failed == 2
        assert len(response.successes) == 0
        assert len(response.failures) == 2

    def test_create_bulk_response_mixed(self):
        """Test bulk response with mixed success and failures."""
        successes = [
            RosbagUploadResponse(id=1, message="Success", filename="rosbag1", git_commit="abc1234"),
            RosbagUploadResponse(id=2, message="Success", filename="rosbag2", git_commit="def5678"),
        ]
        failures = [
            UploadFailure(filename="bad1", error="Missing metadata.yaml"),
        ]

        response = BulkUploadResponse(
            total=3,
            successful=2,
            failed=1,
            successes=successes,
            failures=failures
        )

        assert response.total == 3
        assert response.successful == 2
        assert response.failed == 1
        assert len(response.successes) == 2
        assert len(response.failures) == 1

    def test_bulk_response_serialization(self):
        """Test serializing bulk response to dict."""
        successes = [
            RosbagUploadResponse(id=1, message="Success", filename="rosbag1", git_commit="abc1234"),
        ]
        failures = [
            UploadFailure(filename="bad1", error="Error"),
        ]

        response = BulkUploadResponse(
            total=2,
            successful=1,
            failed=1,
            successes=successes,
            failures=failures
        )

        data = response.model_dump()

        assert isinstance(data, dict)
        assert data["total"] == 2
        assert data["successful"] == 1
        assert data["failed"] == 1
        assert isinstance(data["successes"], list)
        assert isinstance(data["failures"], list)

    def test_bulk_response_counts_match_lists(self):
        """Test that counts match list lengths."""
        successes = [
            RosbagUploadResponse(id=i, message="Success", filename=f"rosbag{i}", git_commit="abc1234")
            for i in range(5)
        ]
        failures = [
            UploadFailure(filename=f"bad{i}", error="Error")
            for i in range(3)
        ]

        response = BulkUploadResponse(
            total=8,
            successful=5,
            failed=3,
            successes=successes,
            failures=failures
        )

        assert response.successful == len(response.successes)
        assert response.failed == len(response.failures)
        assert response.total == response.successful + response.failed

    def test_bulk_response_empty_lists(self):
        """Test bulk response with empty success/failure lists."""
        response = BulkUploadResponse(
            total=0,
            successful=0,
            failed=0,
            successes=[],
            failures=[]
        )

        assert response.total == 0
        assert response.successful == 0
        assert response.failed == 0
        assert len(response.successes) == 0
        assert len(response.failures) == 0


# ============================================================================
# State Field Tests
# ============================================================================

class TestRosbagStateFields:
    """Test RosbagMetadata state-related fields."""

    def test_default_state_is_pending(self):
        """Test that default state is 'pending'."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=1024,
            directory_path="/path/to/rosbag"
        )

        assert metadata.state == "pending"

    def test_all_valid_states(self):
        """Test all valid state values."""
        valid_states = ["pending", "processing", "ready", "failed"]

        for state in valid_states:
            metadata = RosbagMetadata(
                filename="test_rosbag",
                git_commit="abc1234",
                upload_time="2025-07-19T14:15:00",
                total_size=1024,
                directory_path="/path",
                state=state
            )
            assert metadata.state == state



    def test_error_message_field(self):
        """Test error_message field for failed state."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=1024,
            directory_path="/path",
            state="failed",
            error_message="Failed to build turtle_interfaces at commit abc1234"
        )

        assert metadata.state == "failed"
        assert "Failed to build" in metadata.error_message

    def test_state_fields_default_to_none(self):
        """Test that  error_message default to None."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=1024,
            directory_path="/path"
        )

        assert metadata.error_message is None

    def test_state_serialization(self):
        """Test serializing state fields to dict."""
        metadata = RosbagMetadata(
            filename="test_rosbag",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=1024,
            directory_path="/path",
            state="processing"
        )

        data = metadata.model_dump()

        assert data["state"] == "processing"
        assert data["error_message"] is None

    def test_state_deserialization(self):
        """Test creating metadata from dict with state fields."""
        data = {
            "filename": "test_rosbag",
            "git_commit": "abc1234",
            "upload_time": "2025-07-19T14:15:00",
            "total_size": 1024,
            "directory_path": "/path",
            "state": "ready",
            "error_message": None
        }

        metadata = RosbagMetadata(**data)

        assert metadata.state == "ready"

    def test_invalid_state_raises_error(self):
        """Test that invalid state value raises validation error."""
        with pytest.raises(Exception):  # Pydantic ValidationError
            RosbagMetadata(
                filename="test_rosbag",
                git_commit="abc1234",
                upload_time="2025-07-19T14:15:00",
                total_size=1024,
                directory_path="/path",
                state="invalid_state"  # Not a valid state
            )

    def test_complete_metadata_with_state(self):
        """Test complete metadata object with all state fields."""
        metadata = RosbagMetadata(
            id=1,
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="6f27d4891e01e0c7cb4efa8a4ea37d405a5edfbf",
            upload_time="2025-07-19T14:15:00",
            rosbag_date="2025-07-19T14:12:52",
            mission_type="autoX",
            car="Rhea",
            academic_year="2024-2025",
            total_size=1024,
            directory_path="/path/to/rosbag",
            description="Test rosbag",
            state="ready",
            error_message=None
        )

        assert metadata.id == 1
        assert metadata.state == "ready"
        assert metadata.car == "Rhea"


# ============================================================================
# Model Validation Tests
# ============================================================================

class TestModelValidation:
    """Test Pydantic validation errors."""

    def test_metadata_missing_required_field(self):
        """Test that missing required fields raise validation error."""
        with pytest.raises(Exception):  # Pydantic ValidationError
            RosbagMetadata(
                filename="test",
                # Missing git_commit, upload_time, total_size, directory_path
            )

    def test_metadata_invalid_size_type(self):
        """Test that invalid size type raises validation error."""
        with pytest.raises(Exception):  # Pydantic ValidationError
            RosbagMetadata(
                filename="test",
                git_commit="abc1234",
                upload_time="2025-07-19T14:15:00",
                total_size="not_a_number",  # Should be int
                directory_path="/path"
            )

    def test_upload_response_missing_required_field(self):
        """Test that missing required fields raise validation error."""
        with pytest.raises(Exception):  # Pydantic ValidationError
            RosbagUploadResponse(
                id=1,
                message="Success",
                # Missing filename and git_commit
            )

    def test_bulk_response_invalid_list_type(self):
        """Test that invalid list type raises validation error."""
        with pytest.raises(Exception):  # Pydantic ValidationError
            BulkUploadResponse(
                total=1,
                successful=1,
                failed=0,
                successes="not_a_list",  # Should be list
                failures=[]
            )


# ============================================================================
# Model Immutability Tests
# ============================================================================

class TestModelMutability:
    """Test model field updates."""

    def test_metadata_field_update(self):
        """Test updating metadata fields."""
        metadata = RosbagMetadata(
            filename="test",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=1024,
            directory_path="/path"
        )

        # Pydantic v2 models are mutable by default
        metadata.description = "Updated description"
        assert metadata.description == "Updated description"

    def test_metadata_copy(self):
        """Test copying metadata with updates."""
        metadata = RosbagMetadata(
            filename="test",
            git_commit="abc1234",
            upload_time="2025-07-19T14:15:00",
            total_size=1024,
            directory_path="/path"
        )

        # Create copy with updates
        updated = metadata.model_copy(update={"description": "New description"})

        assert metadata.description is None
        assert updated.description == "New description"
        assert metadata.filename == updated.filename


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
