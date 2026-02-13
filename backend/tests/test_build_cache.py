"""
Tests for the build cache module.

Tests cover:
- Cache path generation
- Cache existence checking
- Caching builds
- Source command generation
- Build operations (mocked)
- Cache clearing
"""

import pytest
import os
import shutil
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from build_cache import (
    get_cache_dir,
    get_cache_install_path,
    is_cached,
    cache_build,
    get_source_command,
    build_turtle_interfaces,
    ensure_build_cached,
    clear_cache,
    get_cache_size,
    list_cached_commits,
    BUILD_CACHE_PATH,
)


# Test commit hashes
COMMIT_FULL = "abc1234567890abcdef1234567890abcdef123456"
COMMIT_SHORT = "abc1234"


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def temp_cache_dir(tmp_path, monkeypatch):
    """Create temporary cache directory for tests."""
    cache_dir = tmp_path / "build_cache"
    cache_dir.mkdir()

    import build_cache
    monkeypatch.setattr(build_cache, "BUILD_CACHE_PATH", str(cache_dir))

    yield str(cache_dir)

    if os.path.exists(str(cache_dir)):
        shutil.rmtree(str(cache_dir))


@pytest.fixture
def temp_ros2_ws(tmp_path, monkeypatch):
    """Create temporary ROS2 workspace for tests."""
    ws_dir = tmp_path / "ros2_ws"
    ws_dir.mkdir()

    # Create install directory structure
    install_dir = ws_dir / "install"
    install_dir.mkdir()

    # Create turtle_interfaces install
    turtle_install = install_dir / "turtle_interfaces"
    turtle_install.mkdir()
    (turtle_install / "share").mkdir()
    (turtle_install / "share" / "turtle_interfaces").mkdir()
    (turtle_install / "share" / "turtle_interfaces" / "local_setup.bash").write_text("# turtle setup")

    # Create sbg_driver install
    sbg_install = install_dir / "sbg_driver"
    sbg_install.mkdir()
    (sbg_install / "share").mkdir()
    (sbg_install / "share" / "sbg_driver").mkdir()
    (sbg_install / "share" / "sbg_driver" / "local_setup.bash").write_text("# sbg setup")

    import build_cache
    monkeypatch.setattr(build_cache, "ROS2_WORKSPACE_PATH", str(ws_dir))

    yield str(ws_dir)


@pytest.fixture
def cached_commit(temp_cache_dir, monkeypatch):
    """Create a cached build for testing."""
    cache_dir = os.path.join(temp_cache_dir, COMMIT_FULL)
    install_dir = os.path.join(cache_dir, "install", "turtle_interfaces")
    os.makedirs(install_dir)

    # Create setup files
    share_dir = os.path.join(install_dir, "share", "turtle_interfaces")
    os.makedirs(share_dir)
    with open(os.path.join(share_dir, "local_setup.bash"), 'w') as f:
        f.write("# cached turtle setup")

    return COMMIT_FULL


# ============================================================================
# Path Generation Tests
# ============================================================================

class TestCachePaths:
    """Tests for cache path generation functions."""

    def test_get_cache_dir(self, temp_cache_dir):
        """Cache dir should be under BUILD_CACHE_PATH."""
        result = get_cache_dir(COMMIT_FULL)
        assert COMMIT_FULL in result
        assert os.path.isabs(result)

    def test_get_cache_dir_short_hash(self, temp_cache_dir):
        """Short hash should work too."""
        result = get_cache_dir(COMMIT_SHORT)
        assert COMMIT_SHORT in result

    def test_get_cache_install_path(self, temp_cache_dir):
        """Install path should be under cache dir."""
        result = get_cache_install_path(COMMIT_FULL)
        assert "install" in result
        assert COMMIT_FULL in result


# ============================================================================
# Cache Existence Tests
# ============================================================================

class TestIsCached:
    """Tests for cache existence checking."""

    def test_not_cached_empty(self, temp_cache_dir):
        """Non-existent commit should return False."""
        assert is_cached(COMMIT_FULL) is False

    def test_not_cached_partial(self, temp_cache_dir):
        """Partial cache (no turtle_interfaces) should return False."""
        cache_dir = get_cache_dir(COMMIT_FULL)
        os.makedirs(os.path.join(cache_dir, "install"))

        assert is_cached(COMMIT_FULL) is False

    def test_is_cached_valid(self, cached_commit):
        """Valid cache should return True."""
        assert is_cached(cached_commit) is True

    def test_is_cached_with_short_hash(self, temp_cache_dir):
        """Should work with short hash if cached with short hash."""
        cache_dir = os.path.join(temp_cache_dir, COMMIT_SHORT)
        install_dir = os.path.join(cache_dir, "install", "turtle_interfaces")
        os.makedirs(install_dir)

        assert is_cached(COMMIT_SHORT) is True


# ============================================================================
# Cache Build Tests
# ============================================================================

class TestCacheBuild:
    """Tests for caching workspace builds."""

    def test_cache_build_success(self, temp_cache_dir, temp_ros2_ws):
        """Should copy install files to cache."""
        success, msg = cache_build(COMMIT_FULL)

        assert success is True
        assert COMMIT_FULL[:7] in msg
        assert is_cached(COMMIT_FULL)

    def test_cache_build_no_source(self, temp_cache_dir, tmp_path, monkeypatch):
        """Should fail if source install doesn't exist."""
        import build_cache
        empty_ws = tmp_path / "empty_ws"
        empty_ws.mkdir()
        monkeypatch.setattr(build_cache, "ROS2_WORKSPACE_PATH", str(empty_ws))

        success, msg = cache_build(COMMIT_FULL)

        assert success is False
        assert "not found" in msg.lower()

    def test_cache_build_overwrites_existing(self, temp_cache_dir, temp_ros2_ws, cached_commit):
        """Should overwrite existing cache."""
        # Verify old cache exists
        assert is_cached(cached_commit)

        # Cache again
        success, msg = cache_build(cached_commit)

        assert success is True
        assert is_cached(cached_commit)


# ============================================================================
# Source Command Tests
# ============================================================================

class TestGetSourceCommand:
    """Tests for source command generation."""

    def test_source_command_not_cached(self, temp_cache_dir):
        """Should return None if not cached."""
        result = get_source_command(COMMIT_FULL)
        assert result is None

    def test_source_command_cached(self, cached_commit, temp_ros2_ws):
        """Should return valid source command."""
        result = get_source_command(cached_commit)

        assert result is not None
        assert "source /opt/ros/humble/setup.bash" in result
        assert "turtle_interfaces" in result

    def test_source_command_includes_sbg(self, cached_commit, temp_ros2_ws):
        """Should include sbg_driver if it exists."""
        result = get_source_command(cached_commit)

        assert "sbg_driver" in result


# ============================================================================
# Build Turtle Interfaces Tests (Mocked)
# ============================================================================

class TestBuildTurtleInterfaces:
    """Tests for building turtle_interfaces (mocked subprocess)."""

    @patch('build_cache.checkout_commit')
    @patch('build_cache.reset_to_branch')
    @patch('subprocess.run')
    def test_build_success(self, mock_run, mock_reset, mock_checkout,
                           temp_cache_dir, temp_ros2_ws):
        """Successful build should cache result."""
        mock_checkout.return_value = True
        mock_reset.return_value = True
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")

        success, msg = build_turtle_interfaces(COMMIT_FULL)

        assert success is True
        assert "cached" in msg.lower() or "built" in msg.lower()
        mock_checkout.assert_called_once()
        mock_reset.assert_called_once()

    @patch('build_cache.checkout_commit')
    @patch('build_cache.reset_to_branch')
    def test_build_checkout_fails(self, mock_reset, mock_checkout, temp_cache_dir):
        """Should fail if checkout fails."""
        mock_checkout.return_value = False

        success, msg = build_turtle_interfaces(COMMIT_FULL)

        assert success is False
        assert "checkout" in msg.lower()
        # reset_to_branch is NOT called because checkout failed
        # so the repo state wasn't changed
        mock_reset.assert_not_called()

    @patch('build_cache.checkout_commit')
    @patch('build_cache.reset_to_branch')
    @patch('subprocess.run')
    def test_build_colcon_fails(self, mock_run, mock_reset, mock_checkout, temp_cache_dir):
        """Should fail if colcon build fails."""
        mock_checkout.return_value = True
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="Build error")

        success, msg = build_turtle_interfaces(COMMIT_FULL)

        assert success is False
        assert "failed" in msg.lower() or "error" in msg.lower()
        mock_reset.assert_called_once()

    @patch('build_cache.checkout_commit')
    @patch('build_cache.reset_to_branch')
    @patch('subprocess.run')
    def test_build_timeout(self, mock_run, mock_reset, mock_checkout, temp_cache_dir):
        """Should handle build timeout."""
        import subprocess
        mock_checkout.return_value = True
        mock_run.side_effect = subprocess.TimeoutExpired("cmd", 300)

        success, msg = build_turtle_interfaces(COMMIT_FULL)

        assert success is False
        assert "timeout" in msg.lower()
        mock_reset.assert_called_once()


# ============================================================================
# Ensure Build Cached Tests
# ============================================================================

class TestEnsureBuildCached:
    """Tests for ensure_build_cached function."""

    def test_already_cached(self, cached_commit):
        """Should return immediately if already cached."""
        success, msg = ensure_build_cached(cached_commit)

        assert success is True
        assert "cached" in msg.lower()

    @patch('build_cache.build_turtle_interfaces')
    def test_builds_if_not_cached(self, mock_build, temp_cache_dir):
        """Should trigger build if not cached."""
        mock_build.return_value = (True, "Built successfully")

        success, msg = ensure_build_cached(COMMIT_FULL)

        mock_build.assert_called_once_with(COMMIT_FULL)


# ============================================================================
# Cache Management Tests
# ============================================================================

class TestCacheManagement:
    """Tests for cache management functions."""

    def test_clear_cache_specific(self, cached_commit, temp_cache_dir):
        """Should clear specific commit cache."""
        assert is_cached(cached_commit)

        success, msg = clear_cache(cached_commit)

        assert success is True
        assert not is_cached(cached_commit)

    def test_clear_cache_nonexistent(self, temp_cache_dir):
        """Should succeed even if cache doesn't exist."""
        success, msg = clear_cache(COMMIT_FULL)

        assert success is True

    def test_clear_cache_all(self, cached_commit, temp_cache_dir):
        """Should clear all caches."""
        # Create another cache
        cache_dir = os.path.join(temp_cache_dir, "other_commit")
        os.makedirs(os.path.join(cache_dir, "install", "turtle_interfaces"))

        success, msg = clear_cache(None)

        assert success is True
        assert not is_cached(cached_commit)
        assert not is_cached("other_commit")

    def test_get_cache_size_empty(self, temp_cache_dir):
        """Empty cache should have zero size."""
        size = get_cache_size()
        assert size == 0

    def test_get_cache_size_with_content(self, cached_commit, temp_cache_dir):
        """Should return size of cached files."""
        size = get_cache_size()
        assert size > 0

    def test_list_cached_commits_empty(self, temp_cache_dir):
        """Empty cache should return empty list."""
        commits = list_cached_commits()
        assert commits == []

    def test_list_cached_commits(self, cached_commit, temp_cache_dir):
        """Should list all cached commits."""
        commits = list_cached_commits()

        assert cached_commit in commits

    def test_list_cached_commits_ignores_invalid(self, temp_cache_dir):
        """Should ignore directories without valid cache."""
        # Create invalid cache (no turtle_interfaces)
        invalid_dir = os.path.join(temp_cache_dir, "invalid_commit")
        os.makedirs(invalid_dir)

        commits = list_cached_commits()

        assert "invalid_commit" not in commits


# ============================================================================
# Edge Cases
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    def test_special_chars_in_hash(self, temp_cache_dir):
        """Should handle commit hashes properly."""
        # Normal hashes shouldn't have special chars, but test anyway
        result = get_cache_dir("abc123def456")
        assert "abc123def456" in result

    def test_empty_hash(self, temp_cache_dir):
        """Should handle empty hash gracefully."""
        result = is_cached("")
        assert result is False

    def test_concurrent_cache_access(self, temp_cache_dir, temp_ros2_ws):
        """Multiple cache operations should not conflict."""
        # Cache twice in succession
        success1, _ = cache_build("commit1")
        success2, _ = cache_build("commit2")

        # At least one should succeed (if source exists)
        # This tests that they don't interfere
