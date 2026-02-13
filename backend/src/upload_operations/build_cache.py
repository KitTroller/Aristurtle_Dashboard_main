"""
Build cache management for turtle_interfaces and sbg_driver.

sbg_driver is static (built once, reused across all commits).
turtle_interfaces is per-commit (rebuilt when the commit changes).

Cache structure:
    build_cache/
    ├── _sbg_driver/              <- static, built once
    │   └── install/
    │       └── sbg_driver/
    ├── {commit_hash_1}/          <- per-commit
    │   └── install/
    │       └── turtle_interfaces/
    ├── {commit_hash_2}/
    │   └── install/
    │       └── turtle_interfaces/
"""

import os
import shutil
import subprocess
from typing import Optional, Tuple

from .git_manager import (
    checkout_commit,
    reset_to_branch
)

from ..config import (
    TURTLE_INTERFACES_PATH,
    ROS2_WORKSPACE_PATH,
    BUILD_CACHE_PATH,
    SBG_CACHE_PATH
)


# =========================================================================
# sbg_driver static cache (built once, reused across all commits)
# =========================================================================

def is_sbg_cached() -> bool:
    """Check if sbg_driver has been built and cached."""
    sbg_install = os.path.join(SBG_CACHE_PATH, "install", "sbg_driver")
    return os.path.isdir(sbg_install)


def ensure_sbg_driver_cached() -> Tuple[bool, str]:
    """
    Ensure sbg_driver is built and cached. Only builds once.

    Builds sbg_driver via colcon, then copies the install artifacts
    to the static cache at build_cache/_sbg_driver/install/sbg_driver/.

    Returns:
        Tuple of (success, message)
    """
    if is_sbg_cached():
        return True, "sbg_driver already cached"

    print("ℹ️  sbg_driver not cached, building (one-time)...")

    workspace_abs = os.path.abspath(ROS2_WORKSPACE_PATH)
    build_cmd = (
        "source /opt/ros/humble/setup.bash && "
        f"cd {workspace_abs} && "
        "colcon build --packages-select sbg_driver"
    )

    try:
        result = subprocess.run(
            build_cmd,
            shell=True,
            executable="/bin/bash",
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode != 0:
            error_msg = result.stderr.strip() if result.stderr else result.stdout.strip()
            return False, f"sbg_driver build failed: {error_msg[:500]}"

        # Copy from ros2_ws/install/sbg_driver to static cache
        source_sbg = os.path.join(workspace_abs, "install", "sbg_driver")
        if not os.path.isdir(source_sbg):
            return False, f"sbg_driver build succeeded but install not found: {source_sbg}"

        dest_install = os.path.join(SBG_CACHE_PATH, "install")
        dest_sbg = os.path.join(dest_install, "sbg_driver")

        os.makedirs(dest_install, exist_ok=True)
        if os.path.exists(dest_sbg):
            shutil.rmtree(dest_sbg)
        shutil.copytree(source_sbg, dest_sbg)

        print("✓ sbg_driver built and cached (one-time)")
        return True, "sbg_driver built and cached"

    except subprocess.TimeoutExpired:
        return False, "sbg_driver build timeout after 5 minutes"
    except Exception as e:
        return False, f"sbg_driver build error: {e}"


# =========================================================================
# Per-commit turtle_interfaces cache
# =========================================================================

def get_cache_dir(commit_hash: str) -> str:
    """
    Get the cache directory path for a specific commit hash.

    Args:
        commit_hash: Full or short git commit hash

    Returns:
        Absolute path to the cache directory for this commit
    """
    return os.path.abspath(os.path.join(BUILD_CACHE_PATH, commit_hash))


def get_cache_install_path(commit_hash: str) -> str:
    """
    Get the install path within the cache for a specific commit.

    Args:
        commit_hash: Full or short git commit hash

    Returns:
        Path to install directory within cache
    """
    return os.path.join(get_cache_dir(commit_hash), "install")


def is_cached(commit_hash: str) -> bool:
    """
    Check if a turtle_interfaces build exists in cache for the given commit.

    Args:
        commit_hash: Full or short git commit hash

    Returns:
        True if valid cache exists, False otherwise
    """
    install_path = get_cache_install_path(commit_hash)
    turtle_path = os.path.join(install_path, "turtle_interfaces")
    return os.path.isdir(turtle_path)


def cache_build(commit_hash: str) -> Tuple[bool, str]:
    """
    Copy turtle_interfaces install files to the per-commit cache.

    Args:
        commit_hash: Full or short git commit hash

    Returns:
        Tuple of (success, message)
    """
    source_install = os.path.abspath(
        os.path.join(ROS2_WORKSPACE_PATH, "install")
    )
    source_turtle = os.path.join(source_install, "turtle_interfaces")

    if not os.path.isdir(source_turtle):
        return False, f"Source install not found: {source_turtle}"

    cache_install = get_cache_install_path(commit_hash)
    dest_turtle = os.path.join(cache_install, "turtle_interfaces")

    try:
        os.makedirs(cache_install, exist_ok=True)

        if os.path.exists(dest_turtle):
            shutil.rmtree(dest_turtle)

        shutil.copytree(source_turtle, dest_turtle)

        return True, f"Cached build for {commit_hash[:7]}"

    except (OSError, shutil.Error) as e:
        return False, f"Failed to cache build: {e}"


def get_source_command(commit_hash: str) -> Optional[str]:
    """
    Generate bash command to source the cached build.

    Sources:
    1. ROS2 Humble base
    2. sbg_driver from static cache (built once)
    3. turtle_interfaces from per-commit cache

    Args:
        commit_hash: Full or short git commit hash

    Returns:
        Bash source command string, or None if cache doesn't exist
    """
    if not is_cached(commit_hash):
        return None

    if not is_sbg_cached():
        return None

    # sbg_driver from static cache
    sbg_install = os.path.join(SBG_CACHE_PATH, "install", "sbg_driver")
    sbg_setup = os.path.join(sbg_install, "share", "sbg_driver", "local_setup.bash")

    # turtle_interfaces from per-commit cache
    cache_install = get_cache_install_path(commit_hash)
    turtle_setup = os.path.join(cache_install, "turtle_interfaces", "share",
                                 "turtle_interfaces", "local_setup.bash")

    commands = ["source /opt/ros/humble/setup.bash"]

    if os.path.exists(sbg_setup):
        commands.append(f"source {sbg_setup}")
    else:
        return None

    if os.path.exists(turtle_setup):
        commands.append(f"source {turtle_setup}")
    else:
        install_setup = os.path.join(cache_install, "turtle_interfaces",
                                      "setup.bash")
        if os.path.exists(install_setup):
            commands.append(f"source {install_setup}")
        else:
            return None

    return " && ".join(commands)


def build_turtle_interfaces(commit_hash: str) -> Tuple[bool, str]:
    """
    Build turtle_interfaces at a specific commit and cache the result.

    Steps:
    1. Checkout turtle_interfaces at the commit
    2. Run colcon build for turtle_interfaces only
    3. Cache the install files
    4. Checkout back to main branch

    Args:
        commit_hash: Full git commit hash to build

    Returns:
        Tuple of (success, message)
    """
    try:
        # Step 1: Checkout the commit
        if not checkout_commit(commit_hash, TURTLE_INTERFACES_PATH):
            return False, f"Failed to checkout commit {commit_hash[:7]}"

        # Step 2: Build turtle_interfaces only (sbg_driver is built separately)
        workspace_abs = os.path.abspath(ROS2_WORKSPACE_PATH)
        build_cmd = (
            "source /opt/ros/humble/setup.bash && "
            f"cd {workspace_abs} && "
            "colcon build --packages-select turtle_interfaces"
        )

        result = subprocess.run(
            build_cmd,
            shell=True,
            executable="/bin/bash",
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout for build
        )

        if result.returncode != 0:
            error_msg = result.stderr.strip() if result.stderr else result.stdout.strip()
            return False, f"Build failed: {error_msg[:500]}"

        # Step 3: Cache the build
        success, cache_msg = cache_build(commit_hash)
        if not success:
            return False, cache_msg

        return True, f"Built and cached turtle_interfaces at {commit_hash[:7]}"

    except subprocess.TimeoutExpired:
        return False, "Build timeout after 5 minutes"

    except Exception as e:
        return False, f"Build error: {e}"

    finally:
        # Step 4: Always checkout back to main
        reset_to_branch("main", TURTLE_INTERFACES_PATH)


def ensure_build_cached(commit_hash: str) -> Tuple[bool, str]:
    """
    Ensure builds are available for processing.

    Builds sbg_driver once (static) if not already cached, then
    ensures turtle_interfaces is cached for the given commit.

    Args:
        commit_hash: Full git commit hash

    Returns:
        Tuple of (success, message)
    """
    # sbg_driver: build once, reuse forever
    sbg_ok, sbg_msg = ensure_sbg_driver_cached()
    if not sbg_ok:
        return False, sbg_msg

    if is_cached(commit_hash):
        return True, f"Using cached build for {commit_hash[:7]}"

    print(f"ℹ️  No cache for {commit_hash[:7]}, building...")
    return build_turtle_interfaces(commit_hash)


def clear_cache(commit_hash: str = None) -> Tuple[bool, str]:
    """
    Clear cached builds.

    Args:
        commit_hash: Specific commit to clear, or None to clear all

    Returns:
        Tuple of (success, message)
    """
    try:
        if commit_hash:
            cache_dir = get_cache_dir(commit_hash)
            if os.path.exists(cache_dir):
                shutil.rmtree(cache_dir)
                return True, f"Cleared cache for {commit_hash[:7]}"
            return True, f"No cache existed for {commit_hash[:7]}"
        else:
            if os.path.exists(BUILD_CACHE_PATH):
                shutil.rmtree(BUILD_CACHE_PATH)
                os.makedirs(BUILD_CACHE_PATH)
            return True, "Cleared all build cache"

    except OSError as e:
        return False, f"Failed to clear cache: {e}"


def get_cache_size() -> int:
    """
    Get the total size of the build cache in bytes.

    Returns:
        Total size in bytes
    """
    if not os.path.exists(BUILD_CACHE_PATH):
        return 0

    total = 0
    for dirpath, dirnames, filenames in os.walk(BUILD_CACHE_PATH):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            if os.path.isfile(fp):
                total += os.path.getsize(fp)
    return total


def list_cached_commits() -> list:
    """
    List all commit hashes that have cached builds.

    Returns:
        List of commit hash strings
    """
    if not os.path.exists(BUILD_CACHE_PATH):
        return []

    commits = []
    for name in os.listdir(BUILD_CACHE_PATH):
        path = os.path.join(BUILD_CACHE_PATH, name)
        if os.path.isdir(path) and is_cached(name):
            commits.append(name)

    return commits
