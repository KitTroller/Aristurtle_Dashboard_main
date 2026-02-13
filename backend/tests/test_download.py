"""
Tests for rosbag download operations.

Tests the GET /api/rosbag/{id}/download endpoint including successful downloads,
error cases, and ZIP file structure verification.
"""

import pytest
import sys
import os
import zipfile
import io
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================================
# Download API Tests
# ============================================================================

@pytest.mark.integration
class TestDownloadAPI:
    """Test GET /api/rosbag/{id}/download endpoint."""

    def test_download_existing_rosbag(self, client_with_clean_db, sample_rosbag_dir):
        """Test downloading a rosbag that exists."""
        # Upload rosbag first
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

        # Download rosbag
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")

        assert download_response.status_code == 200
        assert download_response.headers["content-type"] == "application/zip"
        assert "attachment" in download_response.headers["content-disposition"]

    def test_download_nonexistent_rosbag(self, client_with_clean_db):
        """Test downloading a rosbag that doesn't exist."""
        response = client_with_clean_db.get("/api/rosbag/99999/download")

        assert response.status_code == 404
        assert "Rosbag not found" in response.json()["detail"]

    def test_download_returns_valid_zip(self, client_with_clean_db, sample_rosbag_dir):
        """Test that download returns a valid ZIP file."""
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

        # Download rosbag
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")

        # Verify it's a valid ZIP
        zip_content = io.BytesIO(download_response.content)
        assert zipfile.is_zipfile(zip_content)

    def test_download_zip_contains_files(self, client_with_clean_db, sample_rosbag_dir):
        """Test that downloaded ZIP contains the rosbag files."""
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
        rosbag_filename = upload_response.json()["filename"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Download rosbag
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")

        # Check ZIP contents
        zip_content = io.BytesIO(download_response.content)
        with zipfile.ZipFile(zip_content, 'r') as zf:
            namelist = zf.namelist()

            # Should contain files with rosbag name as root directory
            assert any(name.startswith(rosbag_filename) for name in namelist)

            # Should contain metadata.yaml and .db3 file
            assert any("metadata.yaml" in name for name in namelist)
            assert any(".db3" in name for name in namelist)

    def test_download_zip_structure(self, client_with_clean_db, sample_rosbag_dir):
        """Test that downloaded ZIP has correct directory structure."""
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
        rosbag_filename = upload_response.json()["filename"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Download rosbag
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")

        # Verify structure
        zip_content = io.BytesIO(download_response.content)
        with zipfile.ZipFile(zip_content, 'r') as zf:
            for name in zf.namelist():
                # All files should be under rosbag directory
                assert name.startswith(f"{rosbag_filename}/")

    def test_download_zip_file_integrity(self, client_with_clean_db, sample_rosbag_dir):
        """Test that files in ZIP have correct content."""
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

        # Download rosbag
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")

        # Extract and verify a file
        zip_content = io.BytesIO(download_response.content)
        with zipfile.ZipFile(zip_content, 'r') as zf:
            # Find metadata.yaml
            metadata_files = [name for name in zf.namelist() if name.endswith("metadata.yaml")]
            assert len(metadata_files) > 0

            # Read metadata content
            metadata_content = zf.read(metadata_files[0]).decode('utf-8')
            assert "version" in metadata_content

    def test_download_filename_in_header(self, client_with_clean_db, sample_rosbag_dir):
        """Test that download has correct filename in Content-Disposition header."""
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
        rosbag_filename = upload_response.json()["filename"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Download rosbag
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")

        # Check filename in header
        content_disposition = download_response.headers["content-disposition"]
        assert f"filename={rosbag_filename}.zip" in content_disposition

    def test_download_with_invalid_id_type(self, client_with_clean_db):
        """Test download with invalid ID type."""
        response = client_with_clean_db.get("/api/rosbag/not_a_number/download")

        # FastAPI should return 422 for invalid parameter type
        assert response.status_code == 422

    def test_download_with_negative_id(self, client_with_clean_db):
        """Test download with negative ID."""
        response = client_with_clean_db.get("/api/rosbag/-1/download")

        # Should return 404 (not found)
        assert response.status_code == 404


# ============================================================================
# Download Integration Tests
# ============================================================================

@pytest.mark.integration
class TestDownloadIntegration:
    """Test download operations in context of full workflow."""

    def test_upload_download_roundtrip(self, client_with_clean_db, sample_rosbag_dir, tmp_path):
        """Test that uploaded rosbag can be downloaded and extracted correctly."""
        # Upload rosbag
        files = []
        original_files = {}

        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )
                # Store original file sizes for comparison
                original_files[file_path.name] = file_path.stat().st_size

        upload_response = client_with_clean_db.post("/api/upload", files=files)
        rosbag_id = upload_response.json()["id"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Download rosbag
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")

        # Extract to temp directory
        extract_dir = tmp_path / "extracted"
        extract_dir.mkdir()

        zip_content = io.BytesIO(download_response.content)
        with zipfile.ZipFile(zip_content, 'r') as zf:
            zf.extractall(extract_dir)

        # Verify extracted files match original sizes
        for filename, original_size in original_files.items():
            extracted_files = list(extract_dir.rglob(filename))
            assert len(extracted_files) > 0
            assert extracted_files[0].stat().st_size == original_size

    def test_download_multiple_rosbags(self, client_with_clean_db, sample_rosbag_dir, acc_rosbag_dir):
        """Test downloading multiple different rosbags."""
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
        filename1 = response1.json()["filename"]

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
        id2 = response2.json()["id"]
        filename2 = response2.json()["filename"]

        for _, (_, file_handle, _) in files2:
            file_handle.close()

        # Download both
        download1 = client_with_clean_db.get(f"/api/rosbag/{id1}/download")
        download2 = client_with_clean_db.get(f"/api/rosbag/{id2}/download")

        # Verify both are valid ZIPs with different contents
        assert zipfile.is_zipfile(io.BytesIO(download1.content))
        assert zipfile.is_zipfile(io.BytesIO(download2.content))

        # Verify different filenames
        assert filename1 in download1.headers["content-disposition"]
        assert filename2 in download2.headers["content-disposition"]
        assert filename1 != filename2

    def test_download_after_delete_fails(self, client_with_clean_db, sample_rosbag_dir):
        """Test that download fails after rosbag is deleted."""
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

        # Verify download works
        download1 = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")
        assert download1.status_code == 200

        # Delete rosbag
        client_with_clean_db.delete(f"/api/rosbag/{rosbag_id}")

        # Try download again - should fail
        download2 = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")
        assert download2.status_code == 404

    def test_download_preserves_hierarchical_organization(self, client_with_clean_db, sample_rosbag_dir):
        """Test that download works regardless of hierarchical storage organization."""
        # Upload rosbag (will be stored in year/car/mission structure)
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

        # Download should work and return flat structure with rosbag name as root
        download_response = client_with_clean_db.get(f"/api/rosbag/{rosbag_id}/download")
        assert download_response.status_code == 200

        # Verify ZIP structure uses rosbag filename, not hierarchical path
        zip_content = io.BytesIO(download_response.content)
        with zipfile.ZipFile(zip_content, 'r') as zf:
            namelist = zf.namelist()

            # Should NOT contain year/car/mission in paths
            assert not any("2024-2025" in name for name in namelist)
            assert not any("Rhea/" in name for name in namelist)

            # Should use rosbag name as root
            rosbag_filename = upload_response.json()["filename"]
            assert all(name.startswith(f"{rosbag_filename}/") for name in namelist)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
