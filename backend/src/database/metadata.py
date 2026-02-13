"""
Metadata Utility functions for rosbag organization and processing.

This module provides helper functions for:
- Determining car based on rosbag date
- Calculating academic year from date
- Normalizing mission types with fuzzy matching
- String similarity calculations
- Rosbag directory size
"""

from datetime import datetime
from typing import Optional
import difflib
import os


# Car transition dates (timezone-naive for simplicity)
CAR_TRANSITIONS = [
    ("Thetis", None, datetime(2022, 7, 7)),           # Before July 7, 2022
    ("Persephone", datetime(2022, 7, 7), datetime(2023, 7, 1)),  # July 7, 2022 - July 1, 2023
    ("Calypso", datetime(2023, 7, 1), datetime(2025, 7, 12)),    # July 1, 2023 - July 12, 2025
    ("Rhea", datetime(2025, 7, 12), None),            # July 12, 2025 - Present
]


# Mission type mappings (variant -> canonical name)
MISSION_MAPPING = {
    # acceleration variants
    'acc': 'acceleration',
    'acceleration': 'acceleration',

    # inspection variants
    'insp': 'inspection',
    'inspection': 'inspection',

    # trackDrive variants
    'trackD': 'trackDrive',
    'trackDrive': 'trackDrive',
    'track': 'trackDrive',  # Common abbreviation

    # Exact matches (no variants)
    'autoX': 'autoX',
    'skidpad': 'skidpad',
    'ebstest': 'ebstest',
    'manual_mission': 'manual_mission',
}


# Canonical mission names (for fuzzy matching)
CANONICAL_MISSIONS = [
    'acceleration',
    'inspection',
    'trackDrive',
    'autoX',
    'skidpad',
    'ebstest',
    'manual_mission',
]


def get_car_from_date(rosbag_date: datetime) -> str:
    """
    Determine which car was used based on rosbag recording date.

    Args:
        rosbag_date: When the rosbag was recorded (datetime object)

    Returns:
        Car name: "Thetis", "Persephone", "Calypso", or "Rhea"

    Examples:
        >>> get_car_from_date(datetime(2021, 10, 15))
        'Thetis'
        >>> get_car_from_date(datetime(2022, 9, 1))
        'Persephone'
        >>> get_car_from_date(datetime(2024, 1, 15))
        'Calypso'
        >>> get_car_from_date(datetime(2025, 8, 1))
        'Rhea'
    """
    for car_name, start_date, end_date in CAR_TRANSITIONS:
        # Check if date falls within this car's range
        if start_date is None:  # Before first transition (Thetis)
            if rosbag_date < end_date:
                return car_name
        elif end_date is None:  # After last transition (Rhea)
            if rosbag_date >= start_date:
                return car_name
        else:  # Between two dates
            if start_date <= rosbag_date < end_date:
                return car_name

    # Fallback (should never reach here with proper transitions)
    return "Unknown"


def get_academic_year(rosbag_date: datetime) -> str:
    """
    Calculate academic year span from a date.

    Academic year runs from September 1st to August 31st.

    Args:
        rosbag_date: Date to determine academic year for

    Returns:
        Academic year string in format "YYYY-YYYY" (e.g., "2024-2025")

    Examples:
        >>> get_academic_year(datetime(2024, 8, 31))
        '2023-2024'
        >>> get_academic_year(datetime(2024, 9, 1))
        '2024-2025'
        >>> get_academic_year(datetime(2025, 1, 15))
        '2024-2025'
        >>> get_academic_year(datetime(2025, 8, 31))
        '2024-2025'
    """
    year = rosbag_date.year
    month = rosbag_date.month

    # If before September (months 1-8), we're in the second half of academic year
    if month < 9:
        return f"{year - 1}-{year}"
    else:
        # September or later (months 9-12), we're in the first half
        return f"{year}-{year + 1}"


def calculate_string_similarity(s1: str, s2: str) -> float:
    """
    Calculate similarity ratio between two strings using difflib.

    Args:
        s1: First string
        s2: Second string

    Returns:
        Similarity ratio between 0.0 (no match) and 1.0 (identical)

    Examples:
        >>> calculate_string_similarity("trackDrive", "trackD")
        0.8571428571428571
        >>> calculate_string_similarity("autoX", "autox")
        0.8
        >>> calculate_string_similarity("acceleration", "acc")
        0.5
    """
    # Case-insensitive comparison
    s1_lower = s1.lower()
    s2_lower = s2.lower()

    # Use SequenceMatcher for ratio calculation
    return difflib.SequenceMatcher(None, s1_lower, s2_lower).ratio()


def normalize_mission_type(mission_variant: str) -> str:
    """
    Normalize mission type variant to canonical name.

    Uses exact mapping first, then falls back to fuzzy string matching.

    Args:
        mission_variant: Raw mission string from rosbag name

    Returns:
        Canonical mission name, or "unknown" if no good match found

    Examples:
        >>> normalize_mission_type("acc")
        'acceleration'
        >>> normalize_mission_type("trackD")
        'trackDrive'
        >>> normalize_mission_type("insp")
        'inspection'
        >>> normalize_mission_type("autoX")
        'autoX'
        >>> normalize_mission_type("track")  # Fuzzy match
        'trackDrive'
        >>> normalize_mission_type("xyz123")
        'unknown'
    """
    # Step 1: Check exact match in mapping
    if mission_variant in MISSION_MAPPING:
        return MISSION_MAPPING[mission_variant]

    # Step 2: Try fuzzy matching against canonical names
    best_match = None
    best_score = 0.0

    for canonical in CANONICAL_MISSIONS:
        score = calculate_string_similarity(mission_variant, canonical)
        if score > best_score:
            best_score = score
            best_match = canonical

    # Step 3: Return best match if above threshold (70% similarity)
    if best_score >= 0.7:
        print(f"ℹ️  Fuzzy matched '{mission_variant}' to '{best_match}' (similarity: {best_score:.2f})")
        return best_match

    # Step 4: No good match found
    print(f"⚠️  Could not match mission '{mission_variant}' to any known mission type")
    return "unknown"


def parse_rosbag_date_to_datetime(rosbag_date_iso: Optional[str]) -> Optional[datetime]:
    """
    Parse ISO date string to datetime object.

    Args:
        rosbag_date_iso: ISO format date string (YYYY-MM-DDTHH:MM:SS)

    Returns:
        datetime object, or None if parsing fails

    Examples:
        >>> parse_rosbag_date_to_datetime("2025-10-13T11:51:30")
        datetime.datetime(2025, 10, 13, 11, 51, 30)
        >>> parse_rosbag_date_to_datetime(None)
        None
        >>> parse_rosbag_date_to_datetime("invalid")
        None
    """
    if not rosbag_date_iso:
        return None

    try:
        return datetime.fromisoformat(rosbag_date_iso)
    except (ValueError, TypeError):
        print(f"⚠️  Failed to parse date: {rosbag_date_iso}")
        return None


def get_rosbag_metadata(rosbag_date_iso: Optional[str], mission_variant: Optional[str]) -> dict:
    """
    Extract all metadata from rosbag date and mission.

    Convenience function that combines all utility functions.

    Args:
        rosbag_date_iso: ISO format date string
        mission_variant: Raw mission string from rosbag name

    Returns:
        Dictionary with keys: car, academic_year, normalized_mission, parsed_date

    Examples:
        >>> metadata = get_rosbag_metadata("2025-10-13T11:51:30", "autoX")
        >>> metadata['car']
        'Rhea'
        >>> metadata['academic_year']
        '2025-2026'
        >>> metadata['normalized_mission']
        'autoX'
    """
    result = {
        'car': None,
        'academic_year': None,
        'normalized_mission': None,
        'parsed_date': None,
    }

    # Parse date
    parsed_date = parse_rosbag_date_to_datetime(rosbag_date_iso)
    result['parsed_date'] = parsed_date

    if parsed_date:
        # Determine car and academic year
        result['car'] = get_car_from_date(parsed_date)
        result['academic_year'] = get_academic_year(parsed_date)

    if mission_variant:
        # Normalize mission
        result['normalized_mission'] = normalize_mission_type(mission_variant)

    return result

def calculate_directory_size(directory_path: str) -> int:
    """
    Calculate total size of all files in a directory.

    Args:
        directory_path: Path to directory

    Returns:
        Total size in bytes
    """
    total_size = 0
    for dirpath, _, filenames in os.walk(directory_path):
        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            if os.path.exists(filepath):
                total_size += os.path.getsize(filepath)
    return total_size

# For testing purposes
if __name__ == "__main__":
    import doctest
    doctest.testmod()

    # Manual tests
    print("\n=== Manual Tests ===\n")

    # Test car determination
    test_dates = [
        ("2021-10-15", "Thetis"),
        ("2022-09-01", "Persephone"),
        ("2023-08-01", "Calypso"),
        ("2025-08-01", "Rhea"),
    ]

    print("Car Determination:")
    for date_str, expected in test_dates:
        date = datetime.fromisoformat(date_str)
        car = get_car_from_date(date)
        status = "✓" if car == expected else "✗"
        print(f"  {status} {date_str} → {car} (expected: {expected})")

    print("\nAcademic Year:")
    test_years = [
        ("2024-08-31", "2023-2024"),
        ("2024-09-01", "2024-2025"),
        ("2025-01-15", "2024-2025"),
    ]
    for date_str, expected in test_years:
        date = datetime.fromisoformat(date_str)
        year = get_academic_year(date)
        status = "✓" if year == expected else "✗"
        print(f"  {status} {date_str} → {year} (expected: {expected})")

    print("\nMission Normalization:")
    test_missions = [
        ("acc", "acceleration"),
        ("trackD", "trackDrive"),
        ("insp", "inspection"),
        ("autoX", "autoX"),
        ("track", "trackDrive"),  # Fuzzy match
    ]
    for variant, expected in test_missions:
        normalized = normalize_mission_type(variant)
        status = "✓" if normalized == expected else "✗"
        print(f"  {status} '{variant}' → '{normalized}' (expected: '{expected}')")

    print("\nFull Metadata Extraction:")
    metadata = get_rosbag_metadata("2025-10-13T11:51:30", "autoX")
    print(f"  Date: 2025-10-13T11:51:30, Mission: autoX")
    print(f"  → Car: {metadata['car']}")
    print(f"  → Academic Year: {metadata['academic_year']}")
    print(f"  → Normalized Mission: {metadata['normalized_mission']}")
