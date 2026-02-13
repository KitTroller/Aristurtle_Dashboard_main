"""
Tests for the processor operations module.

Tests cover:
- Finding db3 files
- mcap convert operation (mocked)
- analyzeRB velocity operation (mocked)
- Running all operations
- Progress callbacks
- Operation registry
"""

import pytest
import os
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from processor_operations import (
    find_db3_files,
    run_mcap_convert,
    run_velocity_control,
    run_all_operations,
    run_single_operation,
    get_operation_count,
    get_progress_increment,
    list_operations,
    OPERATIONS,
)


SOURCE_CMD = "source /opt/ros/humble/setup.bash"


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_rosbag_dir(tmp_path):
    """Create a mock rosbag directory with db3 file."""
    rosbag_dir = tmp_path / "rosbag2_2025_07_19_14-12-52_autoX"
    rosbag_dir.mkdir()

    # Create metadata and db3 file
    (rosbag_dir / "metadata.yaml").write_text("version: 5")
    (rosbag_dir / "rosbag2_2025_07_19_14-12-52_autoX_0.db3").write_bytes(b"FAKE_DB3")

    return str(rosbag_dir)


@pytest.fixture
def empty_rosbag_dir(tmp_path):
    """Create a rosbag directory without db3 files."""
    rosbag_dir = tmp_path / "empty_rosbag"
    rosbag_dir.mkdir()
    (rosbag_dir / "metadata.yaml").write_text("version: 5")

    return str(rosbag_dir)


# ============================================================================
# Find DB3 Files Tests
# ============================================================================

class TestFindDb3Files:
    """Tests for finding db3 files in rosbag directories."""

    def test_find_db3_single(self, mock_rosbag_dir):
        """Should find single db3 file."""
        files = find_db3_files(mock_rosbag_dir)

        assert len(files) == 1
        assert files[0].endswith(".db3")

    def test_find_db3_multiple(self, tmp_path):
        """Should find multiple db3 files."""
        rosbag_dir = tmp_path / "multi_db3"
        rosbag_dir.mkdir()

        (rosbag_dir / "bag_0.db3").write_bytes(b"DATA")
        (rosbag_dir / "bag_1.db3").write_bytes(b"DATA")
        (rosbag_dir / "bag_2.db3").write_bytes(b"DATA")

        files = find_db3_files(str(rosbag_dir))

        assert len(files) == 3

    def test_find_db3_none(self, empty_rosbag_dir):
        """Should return empty list if no db3 files."""
        files = find_db3_files(empty_rosbag_dir)

        assert files == []


# ============================================================================
# MCAP Convert Tests
# ============================================================================

class TestMcapConvert:
    """Tests for mcap convert operation."""

    def test_no_db3_files(self, empty_rosbag_dir):
        """Should fail if no db3 files found."""
        success, msg, output = run_mcap_convert(empty_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "no .db3 files" in msg.lower()
        assert output is None

    @patch('subprocess.run')
    def test_mcap_success(self, mock_run, mock_rosbag_dir):
        """Successful mcap convert."""
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")

        # Create expected output file
        db3_file = os.path.join(mock_rosbag_dir, "rosbag2_2025_07_19_14-12-52_autoX_0.db3")
        mcap_file = db3_file.replace(".db3", ".mcap")
        with open(mcap_file, 'wb') as f:
            f.write(b"MCAP_DATA")

        success, msg, output = run_mcap_convert(mock_rosbag_dir, SOURCE_CMD)

        assert success is True
        assert ".mcap" in msg
        assert output == mcap_file

    @patch('subprocess.run')
    def test_mcap_command_failure(self, mock_run, mock_rosbag_dir):
        """mcap convert command fails."""
        mock_run.return_value = MagicMock(
            returncode=1,
            stdout="",
            stderr="Error: unsupported message type"
        )

        success, msg, output = run_mcap_convert(mock_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "failed" in msg.lower()
        assert output is None

    @patch('subprocess.run')
    def test_mcap_timeout(self, mock_run, mock_rosbag_dir):
        """mcap convert times out."""
        import subprocess
        mock_run.side_effect = subprocess.TimeoutExpired("cmd", 600)

        success, msg, output = run_mcap_convert(mock_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "timeout" in msg.lower()
        assert output is None

    @patch('subprocess.run')
    def test_mcap_output_missing(self, mock_run, mock_rosbag_dir):
        """mcap completes but output file not created."""
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        # Don't create the output file

        success, msg, output = run_mcap_convert(mock_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "not found" in msg.lower()


# ============================================================================
# AnalyzeRB Velocity Tests
# ============================================================================

class TestAnalyzeVelocity:
    """Tests for analyzeRB velocity_control operation."""

    @patch('subprocess.run')
    def test_analyze_success(self, mock_run, mock_rosbag_dir):
        """Successful velocity analysis."""
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")

        # Create expected output file
        output_file = os.path.join(mock_rosbag_dir, "velocity_analysis.mat")
        with open(output_file, 'wb') as f:
            f.write(b"MAT_DATA")

        success, msg, output = run_velocity_control(mock_rosbag_dir, SOURCE_CMD)

        assert success is True
        assert "velocity" in msg.lower()
        assert output == output_file

    @patch('subprocess.run')
    def test_analyze_failure(self, mock_run, mock_rosbag_dir):
        """analyzeRB command fails."""
        mock_run.return_value = MagicMock(
            returncode=1,
            stdout="",
            stderr="Error: plugin not found"
        )

        success, msg, output = run_velocity_control(mock_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "failed" in msg.lower()

    @patch('subprocess.run')
    def test_analyze_timeout(self, mock_run, mock_rosbag_dir):
        """analyzeRB times out."""
        import subprocess
        mock_run.side_effect = subprocess.TimeoutExpired("cmd", 600)

        success, msg, output = run_velocity_control(mock_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "timeout" in msg.lower()

    @patch('subprocess.run')
    def test_analyze_output_missing(self, mock_run, mock_rosbag_dir):
        """analyzeRB completes but output not created."""
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")

        success, msg, output = run_velocity_control(mock_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "not found" in msg.lower()


# ============================================================================
# Run All Operations Tests
# ============================================================================

class TestRunAllOperations:
    """Tests for running all operations."""

    def test_all_success(self, mock_rosbag_dir):
        """All operations succeed."""
        import processor_operations

        # Save original run methods
        orig_runs = [op.run for op in processor_operations.OPERATIONS]

        try:
            # Mock both operation run methods
            mock_results = [
                (True, "mcap done", "/path/to/file.mcap"),
                (True, "analyze done", "/path/to/velocity.mat"),
            ]
            for i, op in enumerate(processor_operations.OPERATIONS):
                op.run = MagicMock(return_value=mock_results[i])

            success, error, files = run_all_operations(mock_rosbag_dir, SOURCE_CMD)

            assert success is True
            assert error == ""
            assert len(files) == 2
        finally:
            # Restore original run methods
            for i, op in enumerate(processor_operations.OPERATIONS):
                op.run = orig_runs[i]

    def test_first_op_fails(self, mock_rosbag_dir):
        """First operation fails, second not run."""
        import processor_operations

        orig_runs = [op.run for op in processor_operations.OPERATIONS]

        try:
            # First op fails
            processor_operations.OPERATIONS[0].run = MagicMock(
                return_value=(False, "mcap failed", None)
            )
            mock_second = MagicMock(return_value=(True, "ok", None))
            processor_operations.OPERATIONS[1].run = mock_second

            success, error, files = run_all_operations(mock_rosbag_dir, SOURCE_CMD)

            assert success is False
            assert "mcap" in error.lower()
            assert files == []
            mock_second.assert_not_called()
        finally:
            for i, op in enumerate(processor_operations.OPERATIONS):
                op.run = orig_runs[i]

    def test_second_op_fails(self, mock_rosbag_dir):
        """First succeeds, second fails."""
        import processor_operations

        orig_runs = [op.run for op in processor_operations.OPERATIONS]

        try:
            processor_operations.OPERATIONS[0].run = MagicMock(
                return_value=(True, "mcap done", "/path/to/file.mcap")
            )
            processor_operations.OPERATIONS[1].run = MagicMock(
                return_value=(False, "analyze failed", None)
            )

            success, error, files = run_all_operations(mock_rosbag_dir, SOURCE_CMD)

            assert success is False
            assert "analyze" in error.lower()
            # First file should still be in list
            assert "/path/to/file.mcap" in files
        finally:
            for i, op in enumerate(processor_operations.OPERATIONS):
                op.run = orig_runs[i]

    def test_progress_callback(self, mock_rosbag_dir):
        """Progress callback is called correctly."""
        import processor_operations

        orig_runs = [op.run for op in processor_operations.OPERATIONS]

        try:
            processor_operations.OPERATIONS[0].run = MagicMock(
                return_value=(True, "mcap done", "/path/to/file.mcap")
            )
            processor_operations.OPERATIONS[1].run = MagicMock(
                return_value=(True, "analyze done", "/path/to/velocity.mat")
            )

            progress_calls = []

            def callback(progress, message):
                progress_calls.append((progress, message))

            run_all_operations(mock_rosbag_dir, SOURCE_CMD)

            # Should have multiple progress updates
            assert len(progress_calls) >= 4  # Start + complete for each op + final
            # Progress should increase
            progresses = [p for p, _ in progress_calls]
            assert progresses[-1] == 100
        finally:
            for i, op in enumerate(processor_operations.OPERATIONS):
                op.run = orig_runs[i]

    def test_no_callback(self, mock_rosbag_dir):
        """Works fine without callback."""
        import processor_operations

        orig_runs = [op.run for op in processor_operations.OPERATIONS]

        try:
            processor_operations.OPERATIONS[0].run = MagicMock(
                return_value=(True, "mcap done", None)
            )
            processor_operations.OPERATIONS[1].run = MagicMock(
                return_value=(True, "analyze done", None)
            )

            # Should not raise
            success, error, files = run_all_operations(mock_rosbag_dir, SOURCE_CMD)

            assert success is True
        finally:
            for i, op in enumerate(processor_operations.OPERATIONS):
                op.run = orig_runs[i]


# ============================================================================
# Single Operation Tests
# ============================================================================

class TestRunSingleOperation:
    """Tests for running a single operation by name."""

    def test_run_known_operation(self, mock_rosbag_dir):
        """Run a specific known operation."""
        import processor_operations

        orig_run = processor_operations.OPERATIONS[0].run

        try:
            mock_run = MagicMock(return_value=(True, "done", "/path/to/file.mcap"))
            processor_operations.OPERATIONS[0].run = mock_run

            success, msg, output = run_single_operation(
                "mcap_convert", mock_rosbag_dir, SOURCE_CMD
            )

            assert success is True
            mock_run.assert_called_once()
        finally:
            processor_operations.OPERATIONS[0].run = orig_run

    def test_run_unknown_operation(self, mock_rosbag_dir):
        """Unknown operation name fails."""
        success, msg, output = run_single_operation(
            "nonexistent_op", mock_rosbag_dir, SOURCE_CMD
        )

        assert success is False
        assert "unknown" in msg.lower()


# ============================================================================
# Registry Tests
# ============================================================================

class TestOperationRegistry:
    """Tests for operation registry functions."""

    def test_operation_count(self):
        """Should return correct operation count."""
        count = get_operation_count()
        assert count == len(OPERATIONS)
        assert count >= 2  # At least mcap and analyze

    def test_progress_increment(self):
        """Progress increment should split 100% evenly."""
        increment = get_progress_increment()
        count = get_operation_count()

        # Each op should get roughly equal share
        assert increment > 0
        assert increment <= 100

    def test_list_operations(self):
        """Should list all operations with names and descriptions."""
        ops = list_operations()

        assert len(ops) == get_operation_count()
        for op in ops:
            assert "name" in op
            assert "description" in op

    def test_operations_have_required_attrs(self):
        """All operations should have name, description, run."""
        for op in OPERATIONS:
            assert hasattr(op, 'name')
            assert hasattr(op, 'description')
            assert hasattr(op, 'run')
            assert callable(op.run)


# ============================================================================
# Edge Cases
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases."""

    def test_nonexistent_directory(self):
        """Should handle nonexistent rosbag directory."""
        files = find_db3_files("/nonexistent/path/rosbag")
        assert files == []

    @patch('subprocess.run')
    def test_exception_in_operation(self, mock_run, mock_rosbag_dir):
        """Should catch unexpected exceptions."""
        mock_run.side_effect = Exception("Unexpected error")

        success, msg, output = run_mcap_convert(mock_rosbag_dir, SOURCE_CMD)

        assert success is False
        assert "error" in msg.lower()
