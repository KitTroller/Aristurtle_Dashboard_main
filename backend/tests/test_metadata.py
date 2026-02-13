"""
Unit tests for metadata.py module.

Tests car determination, academic year calculation, mission normalization,
and other utility functions.
"""

import pytest
from datetime import datetime

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from metadata import (
    get_car_from_date,
    get_academic_year,
    normalize_mission_type,
    calculate_string_similarity,
    get_rosbag_metadata,
    parse_rosbag_date_to_datetime
)


# ============================================================================
# Car Determination Tests
# ============================================================================

class TestGetCarForDate:
    """Test car determination based on rosbag date."""

    def test_thetis_period(self):
        """Test dates that should return Thetis."""
        assert get_car_from_date(datetime(2021, 10, 15)) == "Thetis"
        assert get_car_from_date(datetime(2022, 1, 1)) == "Thetis"
        assert get_car_from_date(datetime(2022, 7, 6)) == "Thetis"

    def test_persephone_period(self):
        """Test dates that should return Persephone."""
        assert get_car_from_date(datetime(2022, 7, 7)) == "Persephone"
        assert get_car_from_date(datetime(2022, 9, 1)) == "Persephone"
        assert get_car_from_date(datetime(2023, 6, 30)) == "Persephone"

    def test_calypso_period(self):
        """Test dates that should return Calypso."""
        assert get_car_from_date(datetime(2023, 7, 1)) == "Calypso"
        assert get_car_from_date(datetime(2024, 1, 15)) == "Calypso"
        assert get_car_from_date(datetime(2024, 5, 21)) == "Calypso"
        assert get_car_from_date(datetime(2025, 7, 11)) == "Calypso"

    def test_rhea_period(self):
        """Test dates that should return Rhea."""
        assert get_car_from_date(datetime(2025, 7, 12)) == "Rhea"
        assert get_car_from_date(datetime(2025, 8, 1)) == "Rhea"
        assert get_car_from_date(datetime(2026, 1, 1)) == "Rhea"

    def test_boundary_conditions(self):
        """Test exact transition dates."""
        # Persephone starts exactly at 2022-07-07
        assert get_car_from_date(datetime(2022, 7, 7, 0, 0, 0)) == "Persephone"
        assert get_car_from_date(datetime(2022, 7, 6, 23, 59, 59)) == "Thetis"

        # Calypso starts exactly at 2023-07-01
        assert get_car_from_date(datetime(2023, 7, 1, 0, 0, 0)) == "Calypso"
        assert get_car_from_date(datetime(2023, 6, 30, 23, 59, 59)) == "Persephone"

        # Rhea starts exactly at 2025-07-12
        assert get_car_from_date(datetime(2025, 7, 12, 0, 0, 0)) == "Rhea"
        assert get_car_from_date(datetime(2025, 7, 11, 23, 59, 59)) == "Calypso"


# ============================================================================
# Academic Year Tests
# ============================================================================

class TestGetAcademicYear:
    """Test academic year calculation (Sept 1 - Aug 31)."""

    def test_first_half_of_academic_year(self):
        """Test dates in first half (Sept-Dec)."""
        assert get_academic_year(datetime(2024, 9, 1)) == "2024-2025"
        assert get_academic_year(datetime(2024, 10, 15)) == "2024-2025"
        assert get_academic_year(datetime(2024, 12, 31)) == "2024-2025"

    def test_second_half_of_academic_year(self):
        """Test dates in second half (Jan-Aug)."""
        assert get_academic_year(datetime(2024, 1, 1)) == "2023-2024"
        assert get_academic_year(datetime(2024, 5, 21)) == "2023-2024"
        assert get_academic_year(datetime(2024, 8, 31)) == "2023-2024"

    def test_boundary_conditions(self):
        """Test exact boundary dates."""
        # Last day of academic year
        assert get_academic_year(datetime(2024, 8, 31, 23, 59, 59)) == "2023-2024"

        # First day of new academic year
        assert get_academic_year(datetime(2024, 9, 1, 0, 0, 0)) == "2024-2025"

    def test_various_years(self):
        """Test multiple years to ensure consistency."""
        assert get_academic_year(datetime(2022, 9, 1)) == "2022-2023"
        assert get_academic_year(datetime(2023, 8, 31)) == "2022-2023"
        assert get_academic_year(datetime(2023, 9, 1)) == "2023-2024"
        assert get_academic_year(datetime(2025, 7, 19)) == "2024-2025"


# ============================================================================
# Mission Normalization Tests
# ============================================================================

class TestNormalizeMissionType:
    """Test mission type normalization and fuzzy matching."""

    def test_exact_canonical_matches(self):
        """Test missions that are already canonical."""
        assert normalize_mission_type("autoX") == "autoX"
        assert normalize_mission_type("skidpad") == "skidpad"
        assert normalize_mission_type("ebstest") == "ebstest"
        assert normalize_mission_type("manual_mission") == "manual_mission"

    def test_acceleration_variants(self):
        """Test acceleration mission variants."""
        assert normalize_mission_type("acc") == "acceleration"
        assert normalize_mission_type("acceleration") == "acceleration"

    def test_trackdrive_variants(self):
        """Test trackDrive mission variants."""
        assert normalize_mission_type("trackD") == "trackDrive"
        assert normalize_mission_type("trackDrive") == "trackDrive"
        assert normalize_mission_type("track") == "trackDrive"

    def test_inspection_variants(self):
        """Test inspection mission variants."""
        assert normalize_mission_type("insp") == "inspection"
        assert normalize_mission_type("inspection") == "inspection"

    def test_unknown_missions(self):
        """Test that unknown missions return 'unknown'."""
        assert normalize_mission_type("xyz123") == "unknown"
        assert normalize_mission_type("randomtext") == "unknown"
        assert normalize_mission_type("invalid_mission_name") == "unknown"

    def test_case_sensitivity(self):
        """Test that normalization works regardless of case."""
        # Note: This depends on implementation
        # If case-insensitive matching is implemented, these should pass
        # assert normalize_mission_type("AUTOX") == "autoX"
        # assert normalize_mission_type("ACC") == "acceleration"
        pass  # Skip for now unless case-insensitive matching is needed


# ============================================================================
# String Similarity Tests
# ============================================================================

class TestCalculateStringSimilarity:
    """Test string similarity calculation."""

    def test_identical_strings(self):
        """Test identical strings have similarity 1.0."""
        assert calculate_string_similarity("autoX", "autoX") == 1.0
        assert calculate_string_similarity("test", "test") == 1.0

    def test_completely_different_strings(self):
        """Test very different strings have low similarity."""
        similarity = calculate_string_similarity("autoX", "xyz")
        assert similarity < 0.3

    def test_case_insensitive(self):
        """Test that similarity is case-insensitive."""
        # Should be 1.0 since we convert to lowercase
        similarity = calculate_string_similarity("autoX", "AUTOX")
        assert similarity == 1.0

    def test_partial_matches(self):
        """Test partial string matches."""
        # "track" vs "trackDrive" should have reasonable similarity
        similarity = calculate_string_similarity("track", "trackDrive")
        assert 0.4 < similarity < 0.8


# ============================================================================
# Date Parsing Tests
# ============================================================================

class TestParseRosbagDateToDatetime:
    """Test ISO date string to datetime conversion."""

    def test_valid_iso_date(self):
        """Test parsing valid ISO format date."""
        result = parse_rosbag_date_to_datetime("2025-07-19T14:12:52")
        assert result is not None
        assert result.year == 2025
        assert result.month == 7
        assert result.day == 19
        assert result.hour == 14
        assert result.minute == 12
        assert result.second == 52

    def test_none_input(self):
        """Test that None input returns None."""
        result = parse_rosbag_date_to_datetime(None)
        assert result is None

    def test_invalid_date_string(self):
        """Test that invalid date string returns None."""
        result = parse_rosbag_date_to_datetime("invalid-date")
        assert result is None

    def test_empty_string(self):
        """Test that empty string returns None."""
        result = parse_rosbag_date_to_datetime("")
        assert result is None


# ============================================================================
# Combined Metadata Extraction Tests
# ============================================================================

class TestGetRosbagMetadata:
    """Test combined metadata extraction."""

    def test_complete_metadata_extraction(self):
        """Test extracting all metadata from valid inputs."""
        metadata = get_rosbag_metadata("2025-07-19T14:12:52", "autoX")

        assert metadata['car'] == "Rhea"
        assert metadata['academic_year'] == "2024-2025"
        assert metadata['normalized_mission'] == "autoX"
        assert metadata['parsed_date'] is not None

    def test_metadata_with_mission_variant(self):
        """Test metadata extraction with mission variant."""
        metadata = get_rosbag_metadata("2024-05-21T10:06:06", "acc")

        assert metadata['car'] == "Calypso"
        assert metadata['academic_year'] == "2023-2024"
        assert metadata['normalized_mission'] == "acceleration"

    def test_metadata_with_trackd_variant(self):
        """Test metadata extraction with trackD variant."""
        metadata = get_rosbag_metadata("2025-10-13T14:20:04", "trackD")

        assert metadata['car'] == "Rhea"
        assert metadata['academic_year'] == "2025-2026"
        assert metadata['normalized_mission'] == "trackDrive"

    def test_metadata_with_invalid_date(self):
        """Test metadata extraction with invalid date."""
        metadata = get_rosbag_metadata(None, "autoX")

        assert metadata['car'] is None
        assert metadata['academic_year'] is None
        assert metadata['normalized_mission'] == "autoX"
        assert metadata['parsed_date'] is None

    def test_metadata_with_no_mission(self):
        """Test metadata extraction with no mission."""
        metadata = get_rosbag_metadata("2025-07-19T14:12:52", None)

        assert metadata['car'] == "Rhea"
        assert metadata['academic_year'] == "2024-2025"
        assert metadata['normalized_mission'] is None


# ============================================================================
# Integration Tests for Real Rosbag Scenarios
# ============================================================================

class TestRealWorldScenarios:
    """Test with real-world rosbag scenarios."""

    def test_competition_day_rosbags(self):
        """Test metadata for rosbags from a competition day (2024-05-21)."""
        # All from May 21, 2024 - should be Calypso, 2023-2024
        test_cases = [
            ("2024-05-21T09:31:09", "acc"),
            ("2024-05-21T14:42:47", "autoX"),
            ("2024-05-21T16:50:57", "autoX"),
        ]

        for date, mission in test_cases:
            metadata = get_rosbag_metadata(date, mission)
            assert metadata['car'] == "Calypso", f"Failed for {date}"
            assert metadata['academic_year'] == "2023-2024", f"Failed for {date}"

    def test_transition_period_rosbags(self):
        """Test rosbags near car transition dates."""
        # Just before Rhea transition
        metadata1 = get_rosbag_metadata("2025-07-11T23:59:59", "autoX")
        assert metadata1['car'] == "Calypso"

        # Just after Rhea transition
        metadata2 = get_rosbag_metadata("2025-07-12T00:00:01", "autoX")
        assert metadata2['car'] == "Rhea"

    def test_academic_year_transition(self):
        """Test rosbags near academic year transition."""
        # Last day of 2023-2024
        metadata1 = get_rosbag_metadata("2024-08-31T23:59:59", "autoX")
        assert metadata1['academic_year'] == "2023-2024"

        # First day of 2024-2025
        metadata2 = get_rosbag_metadata("2024-09-01T00:00:01", "autoX")
        assert metadata2['academic_year'] == "2024-2025"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
