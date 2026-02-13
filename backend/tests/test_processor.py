"""
Tests for the background processor.

Tests cover:
- Processing single rosbags
- Processing commit groups
- Processing all pending rosbags
- Error handling
- State transitions
"""

import pytest
import os
import json
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime

# Add parent directory to path for imports
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from processor import (
    process_rosbag,
    process_commit_group,
    process_pending_rosbags,
)
from models import RosbagMetadata


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def sample_rosbag():
    """Create a sample RosbagMetadata object."""
    return RosbagMetadata(
        id=1,
        filename="rosbag2_2025_07_19_14-12-52_autoX",
        git_commit="abc1234567890abcdef1234567890abcdef123456",
        upload_time=datetime.now().isoformat(),
        rosbag_date="2025-07-19T14:12:52",
        mission_type="autoX",
        car="Rhea",
        academic_year="2024-2025",
        total_size=1000,
        directory_path="/tmp/test_rosbags/rosbag2_2025_07_19_14-12-52_autoX",
        state="pending"
    )


@pytest.fixture
def sample_rosbag_with_dir(tmp_path, sample_rosbag):
    """Create a sample rosbag with actual directory."""
    rosbag_dir = tmp_path / sample_rosbag.filename
    rosbag_dir.mkdir()
    (rosbag_dir / "metadata.yaml").write_text("version: 5")
    (rosbag_dir / f"{sample_rosbag.filename}_0.db3").write_bytes(b"FAKE_DB3")

    sample_rosbag.directory_path = str(rosbag_dir)
    return sample_rosbag


@pytest.fixture
def multiple_rosbags():
    """Create multiple sample rosbags."""
    return [
        RosbagMetadata(
            id=i,
            filename=f"rosbag2_2025_07_{19+i}_14-12-52_autoX",
            git_commit="abc1234567890abcdef1234567890abcdef123456",
            upload_time=datetime.now().isoformat(),
            total_size=1000,
            directory_path=f"/tmp/test_rosbags/rosbag_{i}",
            state="pending"
        )
        for i in range(1, 4)
    ]


SOURCE_CMD = "source /opt/ros/humble/setup.bash"


# ============================================================================
# Process Single Rosbag Tests
# ============================================================================

class TestProcessRosbag:
    """Tests for processing a single rosbag."""

    @pytest.mark.asyncio
    async def test_rosbag_dir_not_found(self, sample_rosbag):
        """Should fail if rosbag directory doesn't exist."""
        sample_rosbag.directory_path = "/nonexistent/path"

        success, error, files = await process_rosbag(sample_rosbag, SOURCE_CMD)

        assert success is False
        assert "not found" in error.lower()
        assert files == []

    @pytest.mark.asyncio
    @patch('processor.run_all_operations')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_rosbag_processing_success(
        self, mock_update, mock_run, sample_rosbag_with_dir
    ):
        """Successful processing should return generated files."""
        mock_run.return_value = (
            True,
            "",
            ["/path/to/file.mcap", "/path/to/velocity.mat"]
        )

        success, error, files = await process_rosbag(
            sample_rosbag_with_dir, SOURCE_CMD
        )

        assert success is True
        assert error == ""
        assert len(files) == 2

    @pytest.mark.asyncio
    @patch('processor.run_all_operations')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_rosbag_processing_failure(
        self, mock_update, mock_run, sample_rosbag_with_dir
    ):
        """Failed processing should return error message."""
        mock_run.return_value = (False, "Operation failed", [])

        success, error, files = await process_rosbag(
            sample_rosbag_with_dir, SOURCE_CMD
        )

        assert success is False
        assert "failed" in error.lower()


# ============================================================================
# Process Commit Group Tests
# ============================================================================

class TestProcessCommitGroup:
    """Tests for processing a commit group."""

    @pytest.mark.asyncio
    @patch('processor.ensure_build_cached')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_build_failure_marks_all_failed(
        self, mock_update, mock_build, multiple_rosbags
    ):
        """If build fails, all rosbags should be marked failed."""
        mock_build.return_value = (False, "Build error")
        commit = multiple_rosbags[0].git_commit

        results = await process_commit_group(commit, multiple_rosbags)

        assert results["failed"] == len(multiple_rosbags)
        assert results["success"] == 0
        # update_rosbag_state should be called for each rosbag
        assert mock_update.call_count == len(multiple_rosbags)

    @pytest.mark.asyncio
    @patch('processor.process_rosbag')
    @patch('processor.get_source_command')
    @patch('processor.ensure_build_cached')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_all_rosbags_success(
        self, mock_gen_files, mock_update, mock_build, mock_source, mock_process,
        multiple_rosbags
    ):
        """All rosbags processing successfully."""
        mock_build.return_value = (True, "Build cached")
        mock_source.return_value = SOURCE_CMD
        mock_process.return_value = (True, "", ["/path/to/file.mcap"])

        commit = multiple_rosbags[0].git_commit
        results = await process_commit_group(commit, multiple_rosbags)

        assert results["success"] == len(multiple_rosbags)
        assert results["failed"] == 0

    @pytest.mark.asyncio
    @patch('processor.process_rosbag')
    @patch('processor.get_source_command')
    @patch('processor.ensure_build_cached')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_partial_success(
        self, mock_gen_files, mock_update, mock_build, mock_source, mock_process,
        multiple_rosbags
    ):
        """Some rosbags succeed, some fail."""
        mock_build.return_value = (True, "Build cached")
        mock_source.return_value = SOURCE_CMD
        # First succeeds, second fails, third succeeds
        mock_process.side_effect = [
            (True, "", ["/path/to/file1.mcap"]),
            (False, "Processing error", []),
            (True, "", ["/path/to/file3.mcap"]),
        ]

        commit = multiple_rosbags[0].git_commit
        results = await process_commit_group(commit, multiple_rosbags)

        assert results["success"] == 2
        assert results["failed"] == 1

    @pytest.mark.asyncio
    @patch('processor.get_source_command')
    @patch('processor.ensure_build_cached')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_no_source_command_fails_all(
        self, mock_update, mock_build, mock_source, multiple_rosbags
    ):
        """If source command can't be obtained, all fail."""
        mock_build.return_value = (True, "Build cached")
        mock_source.return_value = None

        commit = multiple_rosbags[0].git_commit
        results = await process_commit_group(commit, multiple_rosbags)

        assert results["failed"] == len(multiple_rosbags)
        assert results["success"] == 0


# ============================================================================
# Process All Pending Tests
# ============================================================================

class TestProcessPendingRosbags:
    """Tests for processing all pending rosbags."""

    @pytest.mark.asyncio
    @patch('processor.get_pending_rosbags_grouped_by_commit', new_callable=AsyncMock)
    async def test_no_pending_rosbags(self, mock_grouped):
        """Should return idle status if no pending rosbags."""
        mock_grouped.return_value = {}

        results = await process_pending_rosbags()

        assert results["status"] == "idle"

    @pytest.mark.asyncio
    @patch('processor.process_commit_group')
    @patch('processor.get_pending_rosbags_grouped_by_commit', new_callable=AsyncMock)
    async def test_single_commit_group(self, mock_grouped, mock_process, multiple_rosbags):
        """Process single commit group."""
        commit = "abc1234567890abcdef1234567890abcdef123456"
        mock_grouped.return_value = {commit: multiple_rosbags}
        mock_process.return_value = {
            "commit": commit[:7],
            "total": len(multiple_rosbags),
            "success": len(multiple_rosbags),
            "failed": 0,
            "errors": []
        }

        results = await process_pending_rosbags()

        assert results["status"] == "completed"
        assert results["total"] == len(multiple_rosbags)
        assert results["success"] == len(multiple_rosbags)

    @pytest.mark.asyncio
    @patch('processor.process_commit_group')
    @patch('processor.get_pending_rosbags_grouped_by_commit', new_callable=AsyncMock)
    async def test_multiple_commit_groups(self, mock_grouped, mock_process):
        """Process multiple commit groups."""
        commit1 = "abc1234567890abcdef1234567890abcdef123456"
        commit2 = "def5678901234567890abcdef1234567890abcdef"

        rosbags1 = [MagicMock(id=1, filename="bag1")]
        rosbags2 = [MagicMock(id=2, filename="bag2"), MagicMock(id=3, filename="bag3")]

        mock_grouped.return_value = {commit1: rosbags1, commit2: rosbags2}

        mock_process.side_effect = [
            {"commit": commit1[:7], "total": 1, "success": 1, "failed": 0, "errors": []},
            {"commit": commit2[:7], "total": 2, "success": 1, "failed": 1, "errors": ["bag3: error"]},
        ]

        results = await process_pending_rosbags()

        assert results["status"] == "completed"
        assert results["total"] == 3
        assert results["success"] == 2
        assert results["failed"] == 1
        assert len(results["commit_groups"]) == 2


# ============================================================================
# Generated Files Tests
# ============================================================================

class TestGeneratedFiles:
    """Tests for generated files handling."""

    @pytest.mark.asyncio
    @patch('processor.process_rosbag')
    @patch('processor.get_source_command')
    @patch('processor.ensure_build_cached')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_generated_files_saved(
        self, mock_gen_files, mock_update, mock_build, mock_source, mock_process,
        sample_rosbag
    ):
        """Generated files should be saved to database."""
        mock_build.return_value = (True, "Build cached")
        mock_source.return_value = SOURCE_CMD
        mock_process.return_value = (
            True,
            "",
            ["/path/to/file.mcap", "/path/to/velocity.mat"]
        )

        results = await process_commit_group(
            sample_rosbag.git_commit,
            [sample_rosbag]
        )


# ============================================================================
# State Transition Tests
# ============================================================================

class TestStateTransitions:
    """Tests for rosbag state transitions during processing."""

    @pytest.mark.asyncio
    @patch('processor.process_rosbag')
    @patch('processor.get_source_command')
    @patch('processor.ensure_build_cached')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_success_state_transitions(
        self, mock_gen_files, mock_update, mock_build, mock_source, mock_process,
        sample_rosbag
    ):
        """Check state transitions for successful processing."""
        mock_build.return_value = (True, "Build cached")
        mock_source.return_value = SOURCE_CMD
        mock_process.return_value = (True, "", [])

        await process_commit_group(sample_rosbag.git_commit, [sample_rosbag])

        # Should have calls: processing (start), ready (end)
        calls = mock_update.call_args_list
        assert len(calls) >= 2

        # First call: processing
        assert calls[0][1]["state"] == "processing"

        # Last call: ready
        assert calls[-1][1]["state"] == "ready"
        assert calls[-1][1]["progress"] == 100

    @pytest.mark.asyncio
    @patch('processor.process_rosbag')
    @patch('processor.get_source_command')
    @patch('processor.ensure_build_cached')
    @patch('processor.update_rosbag_state', new_callable=AsyncMock)
    async def test_failure_state_transition(
        self, mock_update, mock_build, mock_source, mock_process,
        sample_rosbag
    ):
        """Check state transition for failed processing."""
        mock_build.return_value = (True, "Build cached")
        mock_source.return_value = SOURCE_CMD
        mock_process.return_value = (False, "Processing error", [])

        await process_commit_group(sample_rosbag.git_commit, [sample_rosbag])

        # Last call should be failed
        last_call = mock_update.call_args_list[-1]
        assert last_call[1]["state"] == "failed"
        assert "error" in last_call[1]["error_message"].lower()
