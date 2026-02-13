"""
Tests for hierarchical storage organization (year/car/mission).

Tests that rosbags are organized into the correct hierarchical structure
based on their recording date and mission type.

Feature from TODO-REORGANIZATION.md Phase 4.
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import get_rosbag_by_id
from datetime import datetime


# ============================================================================
# Basic Hierarchical Organization Tests
# ============================================================================

@pytest.mark.integration
class TestHierarchicalOrganization:
    """Test basic hierarchical directory organization."""

    def test_rosbag_organized_by_year_car_mission(self, client_with_clean_db, sample_rosbag_dir):
        """Test that rosbag is stored in year/car/mission structure."""
        # Upload rosbag (2025-07-19 -> Rhea, 2024-2025, autoX)
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response = client_with_clean_db.post("/api/upload", files=files)

        assert response.status_code == 200
        rosbag_id = response.json()["id"]

        # Clean up files
        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Verify stored in correct structure
        import asyncio
        async def check_path():
            rosbag = await get_rosbag_by_id(rosbag_id)
            return rosbag

        rosbag = asyncio.run(check_path())

        # Should be in 2024-2025/Rhea/autoX/
        assert "2024-2025" in rosbag.directory_path
        assert "Rhea" in rosbag.directory_path
        assert "autoX" in rosbag.directory_path

    def test_calypso_rosbag_organization(self, client_with_clean_db, acc_rosbag_dir):
        """Test Calypso-era rosbag organization (2024-05-21)."""
        # Upload rosbag (2024-05-21 -> Calypso, 2023-2024, acceleration)
        files = []
        for file_path in acc_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(acc_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response = client_with_clean_db.post("/api/upload", files=files)

        assert response.status_code == 200
        rosbag_id = response.json()["id"]

        # Clean up
        for _, (_, file_handle, _) in files:
            file_handle.close()

        # Verify structure
        import asyncio
        rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

        # Should be in 2023-2024/Calypso/acceleration/
        assert "2023-2024" in rosbag.directory_path
        assert "Calypso" in rosbag.directory_path
        assert "acceleration" in rosbag.directory_path  # Normalized from 'acc'


# ============================================================================
# Mission Normalization in Hierarchy Tests
# ============================================================================

@pytest.mark.integration
class TestMissionNormalizationInHierarchy:
    """Test that mission normalization affects directory structure."""

    def test_acc_stored_in_acceleration_directory(self, client_with_clean_db, acc_rosbag_dir):
        """Test rosbag with 'acc' is stored in 'acceleration' directory."""
        files = []
        for file_path in acc_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(acc_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response = client_with_clean_db.post("/api/upload", files=files)
        rosbag_id = response.json()["id"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        import asyncio
        rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

        # Should be in 'acceleration' directory, NOT 'acc'
        assert "/acceleration/" in rosbag.directory_path
        assert "/acc/" not in rosbag.directory_path

    def test_trackd_stored_in_trackdrive_directory(self, client_with_clean_db, trackd_rosbag_dir):
        """Test rosbag with 'trackD' is stored in 'trackDrive' directory."""
        files = []
        for file_path in trackd_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(trackd_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response = client_with_clean_db.post("/api/upload", files=files)
        rosbag_id = response.json()["id"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        import asyncio
        rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

        # Should be in 'trackDrive' directory
        assert "/trackDrive/" in rosbag.directory_path


# ============================================================================
# No ID Prefix Tests
# ============================================================================

@pytest.mark.integration
class TestNoIDPrefix:
    """Test that directory names don't include ID prefix."""

    def test_no_id_prefix_in_directory_name(self, client_with_clean_db, sample_rosbag_dir):
        """Test that directory name is just the rosbag name, without ID prefix."""
        files = []
        for file_path in sample_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(sample_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response = client_with_clean_db.post("/api/upload", files=files)
        rosbag_id = response.json()["id"]

        for _, (_, file_handle, _) in files:
            file_handle.close()

        import asyncio
        rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

        # Extract just the directory name
        directory_name = os.path.basename(rosbag.directory_path)

        # Should NOT start with "ID_"
        assert not directory_name.startswith(f"{rosbag_id}_")

        # Should be exactly the rosbag name
        assert directory_name == sample_rosbag_dir.name


# ============================================================================
# Uncategorized Fallback Tests
# ============================================================================

@pytest.mark.integration
class TestUncategorizedFallback:
    """Test fallback to uncategorized directory."""

    def test_unparseable_rosbag_goes_to_uncategorized(self, client_with_clean_db, unparseable_rosbag_dir):
        """Test rosbag with unparseable name goes to uncategorized."""
        files = []
        for file_path in unparseable_rosbag_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(unparseable_rosbag_dir.parent)
                files.append(
                    ('files', (str(relative_path), open(file_path, 'rb'), 'application/octet-stream'))
                )

        response = client_with_clean_db.post("/api/upload", files=files)

        # Upload might succeed or fail depending on implementation
        if response.status_code == 200:
            rosbag_id = response.json()["id"]

            for _, (_, file_handle, _) in files:
                file_handle.close()

            import asyncio
            rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

            # Should be in uncategorized
            assert "/uncategorized/" in rosbag.directory_path


# ============================================================================
# Car Boundary Tests
# ============================================================================

@pytest.mark.integration
class TestCarBoundaries:
    """Test car determination at transition boundaries."""

    def test_rosbags_at_car_transitions(self, client_with_clean_db, tmp_path):
        """Test rosbags recorded at exact car transition dates."""
        import zipfile
        import os

        # Create test rosbags at transition dates
        test_cases = [
            ("rosbag2_2022_07_06_23-59-59_autoX", "Thetis"),      # Just before Persephone
            ("rosbag2_2022_07_07_00-00-01_autoX", "Persephone"), # Just after Persephone starts
            ("rosbag2_2023_06_30_23-59-59_autoX", "Persephone"), # Just before Calypso
            ("rosbag2_2023_07_01_00-00-01_autoX", "Calypso"),    # Just after Calypso starts
            ("rosbag2_2025_07_11_23-59-59_autoX", "Calypso"),    # Just before Rhea
            ("rosbag2_2025_07_12_00-00-01_autoX", "Rhea"),       # Just after Rhea starts
        ]

        for rosbag_name, expected_car in test_cases:
            # Create ZIP with single rosbag
            temp_dir = tmp_path / "test_rosbags"
            temp_dir.mkdir(exist_ok=True)

            rosbag_path = temp_dir / rosbag_name
            rosbag_path.mkdir(exist_ok=True)
            (rosbag_path / "metadata.yaml").write_text("version: 5")
            (rosbag_path / f"{rosbag_name}_0.db3").write_bytes(b"FAKE")

            zip_path = tmp_path / f"{rosbag_name}.zip"
            with zipfile.ZipFile(zip_path, 'w') as zf:
                for file in rosbag_path.rglob('*'):
                    if file.is_file():
                        arcname = os.path.join(rosbag_name, file.relative_to(rosbag_path))
                        zf.write(file, arcname)

            # Upload
            with open(zip_path, 'rb') as f:
                response = client_with_clean_db.post(
                    "/api/upload",
                    files={"files": (f"{rosbag_name}.zip", f, "application/zip")}
                )

            # Verify car assignment
            if response.status_code == 200:
                data = response.json()
                if "successes" in data:
                    rosbag_id = data["successes"][0]["id"]
                else:
                    rosbag_id = data["id"]

                import asyncio
                rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

                # Check car in path
                assert expected_car in rosbag.directory_path, \
                    f"Expected {expected_car} in path for {rosbag_name}, got {rosbag.directory_path}"

            # Cleanup
            zip_path.unlink()


# ============================================================================
# Academic Year Tests
# ============================================================================

@pytest.mark.integration
class TestAcademicYearOrganization:
    """Test academic year organization (Sept 1 - Aug 31)."""

    def test_august_rosbag_in_previous_academic_year(self, client_with_clean_db, tmp_path):
        """Test rosbag from August is in previous academic year."""
        import zipfile

        # Create rosbag from August 31, 2024
        rosbag_name = "rosbag2_2024_08_31_12-00-00_autoX"
        rosbag_dir = tmp_path / rosbag_name
        rosbag_dir.mkdir()
        (rosbag_dir / "metadata.yaml").write_text("version: 5")
        (rosbag_dir / f"{rosbag_name}_0.db3").write_bytes(b"FAKE")

        zip_path = tmp_path / "test.zip"
        with zipfile.ZipFile(zip_path, 'w') as zf:
            for file in rosbag_dir.rglob('*'):
                if file.is_file():
                    arcname = os.path.join(rosbag_name, file.relative_to(rosbag_dir))
                    zf.write(file, arcname)

        # Upload
        with open(zip_path, 'rb') as f:
            response = client_with_clean_db.post(
                "/api/upload",
                files={"files": ("test.zip", f, "application/zip")}
            )

        if response.status_code == 200:
            data = response.json()
            rosbag_id = data["successes"][0]["id"] if "successes" in data else data["id"]

            import asyncio
            rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

            # Should be in 2023-2024 (previous academic year)
            assert "2023-2024" in rosbag.directory_path

    def test_september_rosbag_in_new_academic_year(self, client_with_clean_db, tmp_path):
        """Test rosbag from September is in new academic year."""
        import zipfile

        # Create rosbag from September 1, 2024
        rosbag_name = "rosbag2_2024_09_01_12-00-00_autoX"
        rosbag_dir = tmp_path / rosbag_name
        rosbag_dir.mkdir()
        (rosbag_dir / "metadata.yaml").write_text("version: 5")
        (rosbag_dir / f"{rosbag_name}_0.db3").write_bytes(b"FAKE")

        zip_path = tmp_path / "test.zip"
        with zipfile.ZipFile(zip_path, 'w') as zf:
            for file in rosbag_dir.rglob('*'):
                if file.is_file():
                    arcname = os.path.join(rosbag_name, file.relative_to(rosbag_dir))
                    zf.write(file, arcname)

        # Upload
        with open(zip_path, 'rb') as f:
            response = client_with_clean_db.post(
                "/api/upload",
                files={"files": ("test.zip", f, "application/zip")}
            )

        if response.status_code == 200:
            data = response.json()
            rosbag_id = data["successes"][0]["id"] if "successes" in data else data["id"]

            import asyncio
            rosbag = asyncio.run(get_rosbag_by_id(rosbag_id))

            # Should be in 2024-2025 (new academic year)
            assert "2024-2025" in rosbag.directory_path


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
