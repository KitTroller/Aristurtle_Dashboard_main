"""
Tests for rosbag name parsing functionality.

Tests the parse_rosbag_name function which extracts date and mission type
from rosbag directory names.

Expected format: rosbag2_YYYY_MM_DD_HH-MM-SS_<mission>
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import parse_rosbag_name


# ============================================================================
# Valid Rosbag Name Tests
# ============================================================================

class TestValidRosbagNames:
    """Test parsing of valid rosbag names."""

    def test_parse_valid_autox_rosbag(self):
        """Test parsing autoX rosbag name."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12-52_autoX")

        assert date == "2025-07-19T14:12:52"
        assert mission == "autoX"

    def test_parse_valid_acc_rosbag(self):
        """Test parsing acceleration rosbag name."""
        date, mission = parse_rosbag_name("rosbag2_2024_05_21_10-06-06_acc")

        assert date == "2024-05-21T10:06:06"
        assert mission == "acc"

    def test_parse_valid_trackd_rosbag(self):
        """Test parsing trackDrive rosbag name."""
        date, mission = parse_rosbag_name("rosbag2_2025_10_13_14-20-04_trackD")

        assert date == "2025-10-13T14:20:04"
        assert mission == "trackD"

    def test_parse_valid_inspection_rosbag(self):
        """Test parsing inspection rosbag name."""
        date, mission = parse_rosbag_name("rosbag2_2024_12_03_15-11-27_insp")

        assert date == "2024-12-03T15:11:27"
        assert mission == "insp"

    def test_parse_valid_skidpad_rosbag(self):
        """Test parsing skidpad rosbag name."""
        date, mission = parse_rosbag_name("rosbag2_2024_08_15_10-30-00_skidpad")

        assert date == "2024-08-15T10:30:00"
        assert mission == "skidpad"

    def test_parse_valid_ebstest_rosbag(self):
        """Test parsing ebstest rosbag name."""
        date, mission = parse_rosbag_name("rosbag2_2024_09_20_16-45-30_ebstest")

        assert date == "2024-09-20T16:45:30"
        assert mission == "ebstest"

    def test_parse_valid_manual_mission_rosbag(self):
        """Test parsing manual_mission rosbag name."""
        date, mission = parse_rosbag_name("rosbag2_2024_11_10_09-15-22_manual_mission")

        assert date == "2024-11-10T09:15:22"
        assert mission == "manual_mission"


# ============================================================================
# Edge Cases for Valid Names
# ============================================================================

class TestEdgeCaseValidNames:
    """Test edge cases that should still parse correctly."""

    def test_parse_midnight_time(self):
        """Test parsing rosbag at midnight."""
        date, mission = parse_rosbag_name("rosbag2_2024_01_01_00-00-00_autoX")

        assert date == "2024-01-01T00:00:00"
        assert mission == "autoX"

    def test_parse_end_of_day(self):
        """Test parsing rosbag at end of day."""
        date, mission = parse_rosbag_name("rosbag2_2024_12_31_23-59-59_ebstest")

        assert date == "2024-12-31T23:59:59"
        assert mission == "ebstest"

    def test_parse_leap_year_date(self):
        """Test parsing rosbag on leap year date."""
        date, mission = parse_rosbag_name("rosbag2_2024_02_29_12-00-00_trackD")

        assert date == "2024-02-29T12:00:00"
        assert mission == "trackD"

    def test_parse_single_digit_mission_name(self):
        """Test with single character mission name."""
        date, mission = parse_rosbag_name("rosbag2_2024_06_15_10-30-00_X")

        assert date == "2024-06-15T10:30:00"
        assert mission == "X"

    def test_parse_numeric_mission_name(self):
        """Test with numeric characters in mission name."""
        date, mission = parse_rosbag_name("rosbag2_2024_06_15_10-30-00_test123")

        assert date == "2024-06-15T10:30:00"
        assert mission == "test123"


# ============================================================================
# Invalid Rosbag Name Tests
# ============================================================================

class TestInvalidRosbagNames:
    """Test parsing of invalid rosbag names."""

    def test_parse_invalid_format(self):
        """Test with completely invalid format."""
        date, mission = parse_rosbag_name("invalid_name_format")

        assert date is None
        assert mission is None

    def test_parse_missing_rosbag2_prefix(self):
        """Test without rosbag2 prefix."""
        date, mission = parse_rosbag_name("2025_07_19_14-12-52_autoX")

        assert date is None
        assert mission is None

    def test_parse_wrong_date_separator(self):
        """Test with wrong separator in date."""
        date, mission = parse_rosbag_name("rosbag2_2025-07-19_14-12-52_autoX")

        assert date is None
        assert mission is None

    def test_parse_wrong_time_separator(self):
        """Test with wrong separator in time."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14:12:52_autoX")

        assert date is None
        assert mission is None

    def test_parse_missing_mission(self):
        """Test without mission type."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12-52")

        assert date is None
        assert mission is None

    def test_parse_incomplete_date(self):
        """Test with incomplete date."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_14-12-52_autoX")

        assert date is None
        assert mission is None

    def test_parse_incomplete_time(self):
        """Test with incomplete time."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12_autoX")

        assert date is None
        assert mission is None

    def test_parse_extra_underscores(self):
        """Test with extra underscores."""
        date, mission = parse_rosbag_name("rosbag2__2025_07_19_14-12-52_autoX")

        assert date is None
        assert mission is None

    def test_parse_empty_string(self):
        """Test with empty string."""
        date, mission = parse_rosbag_name("")

        assert date is None
        assert mission is None

    def test_parse_only_rosbag2(self):
        """Test with only prefix."""
        date, mission = parse_rosbag_name("rosbag2")

        assert date is None
        assert mission is None


# ============================================================================
# Special Character Tests
# ============================================================================

class TestSpecialCharacters:
    """Test handling of special characters."""

    def test_parse_mission_with_dash(self):
        """Test mission name with dash - parses up to dash."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12-52_auto-X")

        # Mission with dash: regex matches up to the dash
        assert date == "2025-07-19T14:12:52"
        assert mission == "auto"

    def test_parse_mission_with_space(self):
        """Test mission name with space - parses up to space."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12-52_auto X")

        # Mission with space: regex matches up to the space
        assert date == "2025-07-19T14:12:52"
        assert mission == "auto"

    def test_parse_uppercase_mission(self):
        """Test with uppercase mission name."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12-52_AUTOX")

        assert date == "2025-07-19T14:12:52"
        assert mission == "AUTOX"

    def test_parse_mixed_case_mission(self):
        """Test with mixed case mission name."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12-52_AutoX")

        assert date == "2025-07-19T14:12:52"
        assert mission == "AutoX"


# ============================================================================
# Date Boundary Tests
# ============================================================================

class TestDateBoundaries:
    """Test edge cases for date values."""

    def test_parse_january_first(self):
        """Test first day of year."""
        date, mission = parse_rosbag_name("rosbag2_2025_01_01_00-00-01_autoX")

        assert date == "2025-01-01T00:00:01"
        assert mission == "autoX"

    def test_parse_december_31st(self):
        """Test last day of year."""
        date, mission = parse_rosbag_name("rosbag2_2025_12_31_23-59-58_autoX")

        assert date == "2025-12-31T23:59:58"
        assert mission == "autoX"

    def test_parse_february_28_non_leap(self):
        """Test Feb 28 in non-leap year."""
        date, mission = parse_rosbag_name("rosbag2_2023_02_28_12-30-00_trackD")

        assert date == "2023-02-28T12:30:00"
        assert mission == "trackD"

    def test_parse_february_29_leap(self):
        """Test Feb 29 in leap year."""
        date, mission = parse_rosbag_name("rosbag2_2024_02_29_15-45-00_acc")

        assert date == "2024-02-29T15:45:00"
        assert mission == "acc"


# ============================================================================
# Real-World Examples
# ============================================================================

class TestRealWorldExamples:
    """Test with actual rosbag names from the system."""

    def test_parse_real_rhea_rosbag(self):
        """Test with actual Rhea-era rosbag."""
        date, mission = parse_rosbag_name("rosbag2_2025_07_19_14-12-52_autoX")

        assert date == "2025-07-19T14:12:52"
        assert mission == "autoX"

    def test_parse_real_calypso_rosbag(self):
        """Test with actual Calypso-era rosbag."""
        date, mission = parse_rosbag_name("rosbag2_2024_05_21_10-06-06_acc")

        assert date == "2024-05-21T10:06:06"
        assert mission == "acc"

    def test_parse_real_trackdrive_rosbag(self):
        """Test with actual trackDrive rosbag."""
        date, mission = parse_rosbag_name("rosbag2_2025_10_13_14-20-04_trackD")

        assert date == "2025-10-13T14:20:04"
        assert mission == "trackD"


# ============================================================================
# Multiple Parsing Tests
# ============================================================================

class TestMultipleParsing:
    """Test parsing multiple rosbags in sequence."""

    def test_parse_multiple_rosbags(self):
        """Test parsing multiple different rosbags."""
        test_cases = [
            ("rosbag2_2025_07_19_14-12-52_autoX", "2025-07-19T14:12:52", "autoX"),
            ("rosbag2_2024_05_21_10-06-06_acc", "2024-05-21T10:06:06", "acc"),
            ("rosbag2_2025_10_13_14-20-04_trackD", "2025-10-13T14:20:04", "trackD"),
            ("rosbag2_2024_12_03_15-11-27_insp", "2024-12-03T15:11:27", "insp"),
        ]

        for rosbag_name, expected_date, expected_mission in test_cases:
            date, mission = parse_rosbag_name(rosbag_name)
            assert date == expected_date
            assert mission == expected_mission

    def test_parse_invalid_among_valid(self):
        """Test that invalid names don't affect valid parsing."""
        # Parse invalid
        date1, mission1 = parse_rosbag_name("invalid_format")
        assert date1 is None
        assert mission1 is None

        # Parse valid after invalid
        date2, mission2 = parse_rosbag_name("rosbag2_2025_07_19_14-12-52_autoX")
        assert date2 == "2025-07-19T14:12:52"
        assert mission2 == "autoX"

        # Parse another invalid
        date3, mission3 = parse_rosbag_name("another_bad_name")
        assert date3 is None
        assert mission3 is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
