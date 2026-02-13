"""
Tests for git_manager module.

Tests git operations for turtle_interfaces submodule including:
- Finding commits before specific dates
- Commit hash operations
- Commit date retrieval
- Commit validation for rosbags
"""

import pytest
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from git_manager import (
    get_commit_before_date,
    get_commit_date,
    validate_commit_for_rosbag,
    checkout_commit,
    get_current_branch,
    reset_to_branch,
    TURTLE_INTERFACES_PATH
)


# Check if turtle_interfaces submodule exists
TURTLE_INTERFACES_EXISTS = os.path.exists(os.path.join(os.path.dirname(__file__), "..", TURTLE_INTERFACES_PATH))


# ============================================================================
# Commit Hash Operations Tests
# ============================================================================

class TestCommitHashOperations:
    """Test commit hash utility functions."""


# ============================================================================
# Git Commit Before Date Tests
# ============================================================================

@pytest.mark.skipif(not TURTLE_INTERFACES_EXISTS, reason="turtle_interfaces submodule not present")
class TestGetCommitBeforeDate:
    """Test finding commits before specific dates."""

    def test_get_commit_before_date_valid(self):
        """Test with a reasonable date."""
        # Use a date that should have commits before it
        commit = get_commit_before_date("2025-07-19T14:12:52")

        assert commit is not None
        assert isinstance(commit, str)
        assert len(commit) == 40  # Full hash

    def test_get_commit_before_date_very_recent(self):
        """Test with a very recent date."""
        from datetime import datetime
        recent_date = datetime.now().isoformat()

        commit = get_commit_before_date(recent_date)
        assert commit is not None
        assert len(commit) == 40

    def test_get_commit_before_date_very_old(self):
        """Test with date before any commits."""
        # Should fall back to earliest commit
        commit = get_commit_before_date("2020-01-01T00:00:00")

        # Should return earliest commit as fallback
        assert commit is not None
        assert len(commit) == 40

    def test_get_commit_before_date_invalid_format(self):
        """Test with invalid date format."""
        commit = get_commit_before_date("invalid-date")
        assert commit is None

    def test_get_commit_before_date_empty(self):
        """Test with empty string."""
        commit = get_commit_before_date("")
        assert commit is None


# ============================================================================
# Get Commit Date Tests
# ============================================================================

@pytest.mark.skipif(not TURTLE_INTERFACES_EXISTS, reason="turtle_interfaces submodule not present")
class TestGetCommitDate:
    """Test retrieving commit dates."""

    def test_get_commit_date_with_head(self):
        """Test getting date of HEAD commit."""
        date = get_commit_date("HEAD")

        assert date is not None
        assert isinstance(date, str)
        # Should be ISO format with timezone
        assert "T" in date

    def test_get_commit_date_invalid_hash(self):
        """Test with invalid commit hash."""
        date = get_commit_date("invalid_hash_12345")
        assert date is None

    def test_get_commit_date_empty(self):
        """Test with empty commit hash."""
        date = get_commit_date("")
        assert date is None


# ============================================================================
# Commit Validation Tests
# ============================================================================

@pytest.mark.skipif(not TURTLE_INTERFACES_EXISTS, reason="turtle_interfaces submodule not present")
class TestValidateCommitForRosbag:
    """Test commit validation for rosbag dates."""

    def test_validate_commit_reasonable_date(self):
        """Test validation with reasonable date difference."""
        # Get HEAD commit
        commit = get_commit_before_date("2025-07-19T14:12:52")

        if commit:
            # Should validate (might warn if >7 days, but returns True)
            result = validate_commit_for_rosbag(
                "2025-07-19T14:12:52",
                commit
            )
            assert isinstance(result, bool)

    def test_validate_commit_same_day(self):
        """Test with commit and rosbag on same day."""
        # Get a recent commit
        from datetime import datetime, timedelta

        recent_date = (datetime.now() - timedelta(days=1)).isoformat()
        commit = get_commit_before_date(recent_date)

        if commit:
            result = validate_commit_for_rosbag(recent_date, commit)
            assert result is True

    def test_validate_commit_invalid_hash(self):
        """Test with invalid commit hash."""
        result = validate_commit_for_rosbag(
            "2025-07-19T14:12:52",
            "invalid_hash"
        )
        assert result is False

    def test_validate_commit_invalid_date(self):
        """Test with invalid rosbag date."""
        # Get a valid commit
        commit = get_commit_before_date("2025-07-19T14:12:52")

        if commit:
            result = validate_commit_for_rosbag("invalid-date", commit)
            assert result is False


# ============================================================================
# Branch Operations Tests (Conditional)
# ============================================================================

@pytest.mark.skipif(not TURTLE_INTERFACES_EXISTS, reason="turtle_interfaces submodule not present")
class TestBranchOperations:
    """Test branch-related operations."""

    def test_get_current_branch(self):
        """Test getting current branch name."""
        branch = get_current_branch()

        # Should return a branch name or None (if detached HEAD)
        assert branch is None or isinstance(branch, str)
        if branch:
            assert len(branch) > 0
            assert branch != "HEAD"  # HEAD means detached

    def test_get_current_branch_with_path(self):
        """Test with explicit path."""
        branch = get_current_branch(TURTLE_INTERFACES_PATH)
        assert branch is None or isinstance(branch, str)


# ============================================================================
# Edge Cases and Error Handling
# ============================================================================

class TestGitManagerEdgeCases:
    """Test edge cases in git_manager functions."""

    def test_get_commit_before_date_with_nonexistent_repo(self):
        """Test with non-existent repository path."""
        commit = get_commit_before_date(
            "2025-07-19T14:12:52",
            repo_path="/nonexistent/path"
        )
        assert commit is None

    def test_get_commit_date_with_nonexistent_repo(self):
        """Test get_commit_date with non-existent repo."""
        date = get_commit_date(
            "HEAD",
            repo_path="/nonexistent/path"
        )
        assert date is None

    def test_validate_commit_with_nonexistent_repo(self):
        """Test validation with non-existent repo."""
        result = validate_commit_for_rosbag(
            "2025-07-19T14:12:52",
            "abc1234",
            repo_path="/nonexistent/path"
        )
        assert result is False


# ============================================================================
# Integration Scenarios
# ============================================================================

@pytest.mark.skipif(not TURTLE_INTERFACES_EXISTS, reason="turtle_interfaces submodule not present")
class TestGitManagerIntegration:
    """Test real-world integration scenarios."""

    def test_full_commit_resolution_workflow(self):
        """Test complete workflow: find commit, get date, validate."""
        rosbag_date = "2025-07-19T14:12:52"

        # Step 1: Find commit before date
        commit = get_commit_before_date(rosbag_date)
        assert commit is not None
        assert len(commit) == 40

        # Step 2: Get short hash

        # Step 3: Get commit date
        commit_date = get_commit_date(commit)
        assert commit_date is not None

        # Step 4: Validate
        is_valid = validate_commit_for_rosbag(rosbag_date, commit)
        assert isinstance(is_valid, bool)

    def test_multiple_date_queries(self):
        """Test querying multiple dates in sequence."""
        dates = [
            "2025-07-19T14:12:52",
            "2024-05-21T10:06:06",
            "2023-12-15T09:00:00"
        ]

        for date in dates:
            commit = get_commit_before_date(date)
            if commit:
                assert len(commit) == 40


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
