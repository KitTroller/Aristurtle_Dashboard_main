"""
Tests for duplicate rosbag detection feature.

Tests that duplicate rosbags (same filename) are rejected with HTTP 409 Conflict.
Feature from TODO-REORGANIZATION.md Phase 3.
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_rosbag_by_filename, add_rosbag
from models import RosbagMetadata
from datetime import datetime


# ============================================================================
# Database-level Duplicate Detection Tests
# ============================================================================

class TestDatabaseDuplicateDetection:
    """Test duplicate detection at database level."""

    @pytest.mark.asyncio
    async def test_get_rosbag_by_filename_exists(self, clean_database):
        """Test retrieving rosbag by filename when it exists."""
        # Add a rosbag
        metadata = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1000,
            directory_path="/test/path",
            car="Rhea",
            academic_year="2024-2025",
            mission_type="autoX"
        )

        rosbag_id = await add_rosbag(metadata)

        # Query by filename
        result = await get_rosbag_by_filename("rosbag2_2025_07_19_14-12-52_autoX")

        assert result is not None
        assert result.id == rosbag_id
        assert result.filename == "rosbag2_2025_07_19_14-12-52_autoX"

    @pytest.mark.asyncio
    async def test_get_rosbag_by_filename_not_exists(self, clean_database):
        """Test that querying for non-existent filename returns None."""
        result = await get_rosbag_by_filename("nonexistent_rosbag")
        assert result is None

    @pytest.mark.asyncio
    async def test_get_rosbag_by_filename_multiple_rosbags(self, clean_database):
        """Test that correct rosbag is returned when multiple exist."""
        # Add multiple rosbags
        for i in range(3):
            metadata = RosbagMetadata(
                filename=f"rosbag_{i}",
                git_commit="abc1234",
                upload_time=datetime.now().isoformat(),
                total_size=1000,
                directory_path=f"/test/path_{i}",
                mission_type="autoX"
            )
            await add_rosbag(metadata)

        # Query for specific one
        result = await get_rosbag_by_filename("rosbag_1")
        assert result is not None
        assert result.filename == "rosbag_1"


# ============================================================================
# API-level Duplicate Detection Tests
# ============================================================================

@pytest.mark.integration
class TestAPIDuplicateDetection:
    """Test duplicate detection through API endpoints."""

    def test_upload_duplicate_rosbag_rejected(self, client_with_clean_db, sample_rosbag_dir):
        """Test that uploading the same rosbag twice results in 409 Conflict."""
        # Prepare file upload
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        # First upload - should succeed
        response1 = client_with_clean_db.post("/api/upload", files=files)

        # Close files and re-open for second upload
        for _, (_, file_handle, _) in files:
            file_handle.close()

        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        # Second upload - should fail with 409
        response2 = client_with_clean_db.post("/api/upload", files=files)

        # Debug: print error if not 409
        if response2.status_code != 409:
            print(f"\nExpected 409, got {response2.status_code}")
            print(f"Response: {response2.json()}")

        assert response1.status_code == 200
        assert response2.status_code == 409
        assert "Duplicate rosbag" in response2.json()["detail"]

        # Cleanup
        for _, (_, file_handle, _) in files:
            file_handle.close()

    def test_duplicate_error_message_includes_info(self, client_with_clean_db, sample_rosbag_dir):
        """Test that duplicate error message includes existing rosbag info."""
        # Upload once
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response1 = client_with_clean_db.post("/api/upload", files=files)
        rosbag_id = response1.json()["id"]

        # Close and re-open files
        for _, (_, file_handle, _) in files:
            file_handle.close()

        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        # Try duplicate
        response2 = client_with_clean_db.post("/api/upload", files=files)

        error_detail = response2.json()["detail"]

        # Should include rosbag ID
        assert f"ID: {rosbag_id}" in error_detail

        # Should include "uploaded:"
        assert "uploaded:" in error_detail

        # Cleanup
        for _, (_, file_handle, _) in files:
            file_handle.close()


# ============================================================================
# Bulk Upload Duplicate Detection Tests
# ============================================================================

@pytest.mark.integration
class TestBulkUploadDuplicateDetection:
    """Test duplicate detection during bulk ZIP uploads."""

    def test_duplicate_within_same_zip(self, client_with_clean_db, tmp_path, sample_rosbag_dir):
        """Test ZIP containing duplicate rosbag names within itself."""
        import zipfile

        # Create ZIP with same rosbag twice
        zip_path = tmp_path / "duplicate_within.zip"

        with zipfile.ZipFile(zip_path, 'w') as zf:
            # Add rosbag first time
            for file in sample_rosbag_dir.rglob('*'):
                if file.is_file():
                    arcname = os.path.join(
                        "dir1",
                        sample_rosbag_dir.name,
                        file.relative_to(sample_rosbag_dir)
                    )
                    zf.write(file, arcname)

            # Add same rosbag again in different directory
            for file in sample_rosbag_dir.rglob('*'):
                if file.is_file():
                    arcname = os.path.join(
                        "dir2",
                        sample_rosbag_dir.name,
                        file.relative_to(sample_rosbag_dir)
                    )
                    zf.write(file, arcname)

        # Upload ZIP
        with open(zip_path, 'rb') as f:
            response = client_with_clean_db.post(
                "/api/upload",
                files={"files": ("duplicate.zip", f, "application/zip")}
            )

        # Should have 1 success and 1 failure (duplicate)
        data = response.json()
        assert data["successful"] == 1
        assert data["failed"] == 1
        assert any("Duplicate" in failure["error"] for failure in data["failures"])

    def test_duplicate_across_separate_uploads(self, client_with_clean_db, tmp_path, sample_rosbag_dir):
        """Test uploading ZIP that contains rosbag already in database."""
        import zipfile

        # First upload as directory
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response1 = client_with_clean_db.post("/api/upload", files=files)
        assert response1.status_code == 200

        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Now create ZIP with same rosbag
        zip_path = tmp_path / "contains_duplicate.zip"

        with zipfile.ZipFile(zip_path, 'w') as zf:
            for file in sample_rosbag_dir.rglob('*'):
                if file.is_file():
                    arcname = os.path.join(
                        sample_rosbag_dir.name,
                        file.relative_to(sample_rosbag_dir)
                    )
                    zf.write(file, arcname)

        # Upload ZIP - should fail due to duplicate
        with open(zip_path, 'rb') as f:
            response2 = client_with_clean_db.post(
                "/api/upload",
                files={"files": ("test.zip", f, "application/zip")}
            )

        data = response2.json()
        assert data["failed"] >= 1
        assert any("Duplicate" in failure["error"] for failure in data["failures"])


# ============================================================================
# Edge Cases
# ============================================================================

class TestDuplicateDetectionEdgeCases:
    """Test edge cases in duplicate detection."""

    @pytest.mark.asyncio
    async def test_case_sensitive_filenames(self, clean_database):
        """Test that filenames are case-sensitive for duplicate detection."""
        # Add rosbag with lowercase
        metadata1 = RosbagMetadata(
            filename="rosbag_lowercase",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1000,
            directory_path="/test/path1",
            mission_type="autoX"
        )
        await add_rosbag(metadata1)

        # Add rosbag with different case - should be treated as different
        metadata2 = RosbagMetadata(
            filename="Rosbag_Lowercase",  # Different case
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1000,
            directory_path="/test/path2",
            mission_type="autoX"
        )

        # This should succeed (different filename due to case)
        rosbag_id2 = await add_rosbag(metadata2)
        assert rosbag_id2 > 0

    @pytest.mark.asyncio
    async def test_similar_but_not_duplicate_names(self, clean_database):
        """Test that similar but not identical names are not treated as duplicates."""
        # Add rosbag
        metadata1 = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-52_autoX",
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1000,
            directory_path="/test/path1",
            mission_type="autoX"
        )
        await add_rosbag(metadata1)

        # Add rosbag with 1 second difference - should be treated as different
        metadata2 = RosbagMetadata(
            filename="rosbag2_2025_07_19_14-12-53_autoX",  # 53 instead of 52
            git_commit="abc1234",
            upload_time=datetime.now().isoformat(),
            total_size=1000,
            directory_path="/test/path2",
            mission_type="autoX"
        )

        # Should succeed (different filename)
        rosbag_id2 = await add_rosbag(metadata2)
        assert rosbag_id2 > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
