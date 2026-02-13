"""
Tests for rosbag delete operations.

Tests the DELETE /api/rosbag/{id} endpoint including successful deletions,
error cases, and filesystem cleanup.
"""

import pytest
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================================
# Delete API Tests
# ============================================================================

@pytest.mark.integration
class TestDeleteAPI:
    """Test DELETE /api/rosbag/{id} endpoint."""

    def test_delete_existing_rosbag(self, client_with_clean_db, sample_rosbag_dir):
        """Test deleting a rosbag that exists."""
        # First upload a rosbag
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        upload_response = client_with_clean_db.post("/api/upload", files=files)
        assert upload_response.status_code == 200

        # Close file handles
        for _, (_, file_handle, _) in files:
            file_handle.close()

        rosbag_id = upload_response.json()["id"]

        # Delete the rosbag
        delete_response = client_with_clean_db.delete(f"/api/rosbag/{rosbag_id}")

        assert delete_response.status_code == 200
        assert delete_response.json()["message"] == "Rosbag deleted successfully"

        # Verify rosbag is gone from database
        get_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}")
        assert get_response.status_code == 404

    def test_delete_nonexistent_rosbag(self, client_with_clean_db):
        """Test deleting a rosbag that doesn't exist."""
        response = client_with_clean_db.delete("/api/rosbag/99999")

        assert response.status_code == 404
        assert "Rosbag not found" in response.json()["detail"]

    def test_delete_rosbag_removes_from_disk(self, client_with_clean_db, sample_rosbag_dir):
        """Test that delete removes rosbag directory from disk."""
        # Upload rosbag
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        upload_response = client_with_clean_db.post("/api/upload", files=files)
        rosbag_id = upload_response.json()["id"]

        # Close file handles
        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Get rosbag to find its directory
        import asyncio
        from database import get_rosbag_by_id

        async def get_dir():
            rosbag = await get_rosbag_by_id(rosbag_id)
            return rosbag.directory_path

        directory_path = asyncio.run(get_dir())

        # Verify directory exists before delete
        assert os.path.exists(directory_path)

        # Delete rosbag
        delete_response = client_with_clean_db.delete(f"/api/rosbag/{rosbag_id}")
        assert delete_response.status_code == 200

        # Verify directory was removed
        assert not os.path.exists(directory_path)

    def test_delete_multiple_rosbags(self, client_with_clean_db, sample_rosbag_dir, acc_rosbag_dir):
        """Test deleting multiple rosbags."""
        # Upload first rosbag
        files1 = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files1.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response1 = client_with_clean_db.post("/api/upload", files=files1)
        id1 = response1.json()["id"]

        for _, (_, file_handle, _) in files1:
            file_handle.close()

        # Upload second rosbag
        files2 = []
        for file_path in acc_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(acc_rosbag_dir.parent)
                files2.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response2 = client_with_clean_db.post("/api/upload", files=files2)
        id2 = response2.json()["id"]

        for _, (_, file_handle, _) in files2:
            file_handle.close()

        # Delete first rosbag
        delete1 = client_with_clean_db.delete(f"/api/rosbag/{id1}")
        assert delete1.status_code == 200

        # Verify first is gone, second still exists
        assert client_with_clean_db.get(f"/api/rosbag/{id1}").status_code == 404
        assert client_with_clean_db.get(f"/api/rosbag/{id2}").status_code == 200

        # Delete second rosbag
        delete2 = client_with_clean_db.delete(f"/api/rosbag/{id2}")
        assert delete2.status_code == 200

        # Verify both are gone
        assert client_with_clean_db.get(f"/api/rosbag/{id1}").status_code == 404
        assert client_with_clean_db.get(f"/api/rosbag/{id2}").status_code == 404

    def test_delete_same_rosbag_twice(self, client_with_clean_db, sample_rosbag_dir):
        """Test that deleting same rosbag twice returns 404 on second attempt."""
        # Upload rosbag
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        upload_response = client_with_clean_db.post("/api/upload", files=files)
        rosbag_id = upload_response.json()["id"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        # First delete - should succeed
        delete1 = client_with_clean_db.delete(f"/api/rosbag/{rosbag_id}")
        assert delete1.status_code == 200

        # Second delete - should fail with 404
        delete2 = client_with_clean_db.delete(f"/api/rosbag/{rosbag_id}")
        assert delete2.status_code == 404

    def test_delete_with_invalid_id_type(self, client_with_clean_db):
        """Test delete with invalid ID type."""
        response = client_with_clean_db.delete("/api/rosbag/not_a_number")

        # FastAPI should return 422 for invalid parameter type
        assert response.status_code == 422

    def test_delete_with_negative_id(self, client_with_clean_db):
        """Test delete with negative ID."""
        response = client_with_clean_db.delete("/api/rosbag/-1")

        # Should return 404 (not found)
        assert response.status_code == 404

    def test_delete_with_zero_id(self, client_with_clean_db):
        """Test delete with zero ID."""
        response = client_with_clean_db.delete("/api/rosbag/0")

        # Should return 404 (not found)
        assert response.status_code == 404


# ============================================================================
# Delete Operation Integration Tests
# ============================================================================

@pytest.mark.integration
class TestDeleteIntegration:
    """Test delete operations in context of full workflow."""

    def test_upload_delete_upload_same_name(self, client_with_clean_db, sample_rosbag_dir):
        """Test uploading, deleting, then re-uploading rosbag with same name."""
        # Upload rosbag
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        upload1 = client_with_clean_db.post("/api/upload", files=files)
        assert upload1.status_code == 200
        id1 = upload1.json()["id"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Delete rosbag
        delete_response = client_with_clean_db.delete(f"/api/rosbag/{id1}")
        assert delete_response.status_code == 200

        # Re-upload same rosbag (should succeed since deleted)
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        upload2 = client_with_clean_db.post("/api/upload", files=files)
        assert upload2.status_code == 200

        id2 = upload2.json()["id"]
        assert id2 != id1  # Should have different ID

        for _, (_, file_handle, _) in files:
            file_handle.close()

    def test_list_rosbags_after_delete(self, client_with_clean_db, sample_rosbag_dir, acc_rosbag_dir):
        """Test that deleted rosbags don't appear in list."""
        # Upload two rosbags
        files1 = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files1.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response1 = client_with_clean_db.post("/api/upload", files=files1)
        id1 = response1.json()["id"]

        for _, (_, file_handle, _) in files1:
            file_handle.close()

        files2 = []
        for file_path in acc_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(acc_rosbag_dir.parent)
                files2.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response2 = client_with_clean_db.post("/api/upload", files=files2)

        for _, (_, file_handle, _) in files2:
            file_handle.close()

        # List should show 2 rosbags
        list1 = client_with_clean_db.get("/api/rosbags")
        assert len(list1.json()) == 2

        # Delete one rosbag
        client_with_clean_db.delete(f"/api/rosbag/{id1}")

        # List should show 1 rosbag
        list2 = client_with_clean_db.get("/api/rosbags")
        assert len(list2.json()) == 1

    def test_delete_all_rosbags(self, client_with_clean_db, sample_rosbag_dir, acc_rosbag_dir, trackd_rosbag_dir):
        """Test deleting all rosbags leaves empty database."""
        # Upload multiple rosbags
        rosbag_dirs = [sample_rosbag_dir, acc_rosbag_dir, trackd_rosbag_dir]
        ids = []

        for rosbag_dir in rosbag_dirs:
            files = []
            for file_path in rosbag_dir.rglob('*'):
                if file_path.is_file():
                    relative_path = file_path.relative_to(rosbag_dir.parent)
                    files.append(
                        ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                    )

            response = client_with_clean_db.post("/api/upload", files=files)
            ids.append(response.json()["id"])

            for _, (_, file_handle, _) in files:
                file_handle.close()

        # Verify all uploaded
        list_before = client_with_clean_db.get("/api/rosbags")
        assert len(list_before.json()) == 3

        # Delete all
        for rosbag_id in ids:
            delete_response = client_with_clean_db.delete(f"/api/rosbag/{rosbag_id}")
            assert delete_response.status_code == 200

        # Verify all deleted
        list_after = client_with_clean_db.get("/api/rosbags")
        assert len(list_after.json()) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
