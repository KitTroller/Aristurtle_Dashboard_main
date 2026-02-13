"""
Tests for finished_status module.

Tests cover:
- extract_track_date: parsing rosbag names to track dates
- determine_finished_status: mission status to finished_status mapping
- get_finished_status_path: path calculation for finished/not_finished hierarchy
"""

import pytest
import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from finished_status import (
    extract_track_date,
    determine_finished_status,
    read_mission_status,
    get_finished_status_path,
    get_failed_path,
    move_failed_rosbag,
)


class TestExtractTrackDate:
    """Tests for extract_track_date function."""

    def test_valid_rosbag_name_returns_formatted_date(self):
        """Standard rosbag name returns properly formatted date with full year."""
        result = extract_track_date("rosbag2_2025_01_15_14-30-00_autoX")
        assert result == "15 January 2025"

    def test_different_month_formats_correctly(self):
        """Various months format correctly."""
        assert extract_track_date("rosbag2_2025_07_19_10-00-00_skidpad") == "19 July 2025"
        assert extract_track_date("rosbag2_2024_12_25_08-15-30_trackDrive") == "25 December 2024"
        assert extract_track_date("rosbag2_2025_03_01_12-00-00_acceleration") == "01 March 2025"

    def test_invalid_rosbag_name_returns_unknown(self):
        """Invalid format returns 'Unknown Date'."""
        assert extract_track_date("invalid_name") == "Unknown Date"
        assert extract_track_date("rosbag_2025_01_15") == "Unknown Date"  # missing 2 in rosbag2
        assert extract_track_date("") == "Unknown Date"

    def test_invalid_date_returns_unknown(self):
        """Invalid date values return 'Unknown Date'."""
        assert extract_track_date("rosbag2_2025_13_15_14-30-00_autoX") == "Unknown Date"  # month 13
        assert extract_track_date("rosbag2_2025_02_30_14-30-00_autoX") == "Unknown Date"  # Feb 30

    def test_full_year_format(self):
        """Verify full year (2025) not short year (25)."""
        result = extract_track_date("rosbag2_2025_01_15_14-30-00_autoX")
        assert "2025" in result
        assert " 25" not in result  # Should not have short year


class TestDetermineFinishedStatus:
    """Tests for determine_finished_status function."""

    def test_finished_status_returns_finished(self):
        """FINISHED mission status returns 'finished'."""
        assert determine_finished_status("FINISHED") == "finished"
        assert determine_finished_status("finished") == "finished"
        assert determine_finished_status("Finished") == "finished"

    def test_other_status_returns_not_finished(self):
        """Non-FINISHED status returns 'not_finished'."""
        assert determine_finished_status("NOT_FINISHED") == "not_finished"
        assert determine_finished_status("IN_PROGRESS") == "not_finished"
        assert determine_finished_status("ABORTED") == "not_finished"

    def test_none_returns_not_finished(self):
        """None mission status returns 'not_finished'."""
        assert determine_finished_status(None) == "not_finished"

    def test_empty_string_returns_not_finished(self):
        """Empty string returns 'not_finished'."""
        assert determine_finished_status("") == "not_finished"
        assert determine_finished_status("  ") == "not_finished"


class TestGetFinishedStatusPath:
    """Tests for get_finished_status_path function - new path structure."""

    def test_standard_path_transformation(self):
        """Standard path transforms correctly with mission in hierarchy."""
        current = "/home/user/rosbags/2024-2025/Rhea/autoX/rosbag2_2025_01_15_14-30-00_autoX"
        result = get_finished_status_path(current, "finished", "autoX")

        # Expected: /home/user/rosbags/2024-2025/Rhea/15 January 2025/autoX/finished/rosbag2_...
        assert "rosbags" in result
        assert "2024-2025" in result
        assert "Rhea" in result
        assert "15 January 2025" in result  # track_date extracted from rosbag name
        assert "autoX" in result
        assert "finished" in result
        assert "rosbag2_2025_01_15_14-30-00_autoX" in result

    def test_path_order_is_correct(self):
        """Verify the order: year/car/track_date/mission/finished_status/rosbag_name."""
        current = "/home/user/rosbags/2024-2025/Rhea/autoX/rosbag2_2025_01_15_14-30-00_autoX"
        result = get_finished_status_path(current, "finished", "autoX")

        # Split and verify order
        parts = result.split(os.sep)
        rosbags_idx = parts.index("rosbags")

        assert parts[rosbags_idx + 1] == "2024-2025"  # year
        assert parts[rosbags_idx + 2] == "Rhea"  # car
        assert parts[rosbags_idx + 3] == "15 January 2025"  # track_date
        assert parts[rosbags_idx + 4] == "autoX"  # mission
        assert parts[rosbags_idx + 5] == "finished"  # finished_status
        assert "rosbag2_2025_01_15_14-30-00_autoX" in parts[rosbags_idx + 6]  # rosbag_name

    def test_not_finished_status(self):
        """Path with not_finished status."""
        current = "/home/user/rosbags/2024-2025/Rhea/skidpad/rosbag2_2025_07_19_10-00-00_skidpad"
        result = get_finished_status_path(current, "not_finished", "skidpad")

        assert "not_finished" in result
        assert "19 July 2025" in result
        assert "skidpad" in result

    def test_mission_type_parameter_overrides_path(self):
        """mission_type parameter should override mission extracted from path."""
        current = "/home/user/rosbags/2024-2025/Rhea/autoX/rosbag2_2025_01_15_14-30-00_autoX"
        result = get_finished_status_path(current, "finished", "trackDrive")

        parts = result.split(os.sep)
        rosbags_idx = parts.index("rosbags")
        # Mission should be trackDrive (from parameter), not autoX (from path)
        assert parts[rosbags_idx + 4] == "trackDrive"

    def test_relative_path(self):
        """Relative paths should be handled correctly."""
        current = "rosbags/2024-2025/Rhea/autoX/rosbag2_2025_01_15_14-30-00_autoX"
        result = get_finished_status_path(current, "finished", "autoX")

        # Should NOT start with /
        assert not result.startswith(os.sep)
        assert "15 January 2025" in result
        assert "autoX" in result
        assert "finished" in result

    def test_absolute_path_preserved(self):
        """Absolute paths should remain absolute."""
        current = "/home/user/rosbags/2024-2025/Rhea/autoX/rosbag2_2025_01_15_14-30-00_autoX"
        result = get_finished_status_path(current, "finished", "autoX")

        assert result.startswith(os.sep)

    def test_different_missions(self):
        """Test with different mission types."""
        missions = ["autoX", "skidpad", "acceleration", "trackDrive"]

        for mission in missions:
            current = f"/home/user/rosbags/2024-2025/Rhea/{mission}/rosbag2_2025_01_15_14-30-00_{mission}"
            result = get_finished_status_path(current, "finished", mission)

            parts = result.split(os.sep)
            rosbags_idx = parts.index("rosbags")
            assert parts[rosbags_idx + 4] == mission


class TestFailedRosbagPath:
    """Tests for failed rosbag path calculation and move."""

    def test_get_failed_path_structure(self):
        """Failed path should have 'failed' as the status directory."""
        current = "/home/user/rosbags/2024-2025/Rhea/autoX/rosbag2_2025_01_15_14-30-00_autoX"
        result = get_failed_path(current, "autoX")

        # Verify structure: year/car/track_date/mission/failed/rosbag_name
        parts = result.split(os.sep)
        rosbags_idx = parts.index("rosbags")

        assert parts[rosbags_idx + 1] == "2024-2025"  # year
        assert parts[rosbags_idx + 2] == "Rhea"  # car
        assert parts[rosbags_idx + 3] == "15 January 2025"  # track_date
        assert parts[rosbags_idx + 4] == "autoX"  # mission
        assert parts[rosbags_idx + 5] == "failed"  # status
        assert "rosbag2_2025_01_15_14-30-00_autoX" in parts[rosbags_idx + 6]

    def test_move_failed_rosbag_nonexistent_path(self):
        """Move should fail gracefully if source doesn't exist."""
        success, new_path, error = move_failed_rosbag(
            "/nonexistent/path/rosbag", "autoX"
        )

        assert success is False
        assert "does not exist" in error

    def test_move_failed_rosbag_creates_directory(self, tmp_path):
        """Move should create target directory structure."""
        # Create source structure
        rosbag_name = "rosbag2_2025_01_15_14-30-00_autoX"
        source = tmp_path / "rosbags" / "2024-2025" / "Rhea" / "autoX" / rosbag_name
        source.mkdir(parents=True)
        (source / "test.db3").write_text("test data")

        success, new_path, error = move_failed_rosbag(str(source), "autoX")

        assert success is True
        assert error == ""
        assert os.path.exists(new_path)
        assert "failed" in new_path
        assert "15 January 2025" in new_path
        assert os.path.exists(os.path.join(new_path, "test.db3"))
