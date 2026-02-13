"""
Git operations for managing the turtle_interfaces repository.

This module handles:
- Finding commits before a specific date
- Checking out specific commits
- Building ROS2 workspace (for future Docker integration)
"""

import subprocess
import os
from datetime import datetime
from typing import Optional, Tuple

from ..config import(
    TURTLE_INTERFACES_PATH,
    CACHE_FILE
)


def should_pull_from_remote() -> bool:
    """
    Check if we should pull from remote based on last pull time.

    Returns True if:
    - No cache file exists (first time)
    - Last pull was more than 24 hours ago

    Returns:
        True if we should pull, False otherwise
    """
    if not os.path.exists(CACHE_FILE):
        return True

    try:
        with open(CACHE_FILE, 'r') as f:
            last_pull_timestamp = float(f.read().strip())

        # Check if more than 24 hours (86400 seconds) have passed
        time_since_pull = datetime.now().timestamp() - last_pull_timestamp
        return time_since_pull > 86400

    except (ValueError, IOError) as e:
        print(f"⚠️  Error reading pull cache, will pull: {e}")
        return True


def pull_latest_commits(repo_path: str = TURTLE_INTERFACES_PATH) -> bool:
    """
    Pull latest commits from remote repository.

    This updates both remote tracking branches and the working directory.
    Cache is updated on success to prevent pulling on every upload.

    Args:
        repo_path: Path to the git repository

    Returns:
        True if successful, False if error
    """
    try:
        # Fetch from remote (works regardless of HEAD state)
        result = subprocess.run(
            ["git", "-C", repo_path, "fetch", "origin"],
            capture_output=True,
            text=True,
            check=True,
            timeout=30  # 30 second timeout
        )

        # Update cache file with current timestamp
        with open(CACHE_FILE, 'w') as f:
            f.write(str(datetime.now().timestamp()))

        print(f"✓ Fetched latest commits from turtle_interfaces remote")
        return True

    except subprocess.TimeoutExpired:
        print(f"⚠️  Git pull timeout after 30s - continuing with local commits")
        # Still update cache to avoid retrying on every upload
        try:
            with open(CACHE_FILE, 'w') as f:
                f.write(str(datetime.now().timestamp()))
        except IOError:
            pass
        return False
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Git pull failed - continuing with local commits")
        print(f"  Error: {e.stderr.strip() if e.stderr else str(e)}")
        return False
    except IOError as e:
        print(f"⚠️  Could not update pull cache: {e}")
        # Pull succeeded but cache update failed - not critical
        return True


def ensure_latest_commits(repo_path: str = TURTLE_INTERFACES_PATH) -> None:
    """
    Ensure we have the latest commits from remote.

    Pulls from remote only if:
    - First upload of the day (>24 hours since last pull)
    - No previous pull cache exists

    This is called before resolving commit hashes for rosbag uploads.
    """
    if should_pull_from_remote():
        print(f"ℹ️  Checking for new commits in turtle_interfaces...")
        pull_latest_commits(repo_path)
    else:
        print(f"ℹ️  Using cached commits (last pull < 24 hours ago)")


def get_commit_before_date(date_str: str, repo_path: str = TURTLE_INTERFACES_PATH) -> Optional[str]:
    """
    Find the last commit in turtle_interfaces before a given date.

    Args:
        date_str: ISO format date string (YYYY-MM-DDTHH:MM:SS)
        repo_path: Path to the git repository

    Returns:
        Full 40-character commit hash, or None if not found or error
    """
    try:

        # Query origin/main to include fetched remote commits
        result = subprocess.run(
            ["git", "-C", repo_path, "log", "origin/main", f"--before={date_str}", "--format=%H", "-1"],
            capture_output=True,
            text=True,
            check=True
        )

        commit_hash = result.stdout.strip()

        if not commit_hash:
            print(f"⚠️  No commits found before {date_str} in turtle_interfaces")
            # Fallback: get the first commit ever
            result = subprocess.run(
                ["git", "-C", repo_path, "rev-list", "--max-parents=0", "origin/main"],
                capture_output=True,
                text=True,
                check=True
            )
            commit_hash = result.stdout.strip()
            print(f"ℹ️  Using earliest commit: {commit_hash[:7]}")

        return commit_hash if commit_hash else None

    except (subprocess.CalledProcessError, ValueError) as e:
        print(f"❌ Error getting commit before date: {e}")
        return None


def get_commit_date(commit_hash: str, repo_path: str = TURTLE_INTERFACES_PATH) -> Optional[str]:
    """
    Get the date of a specific commit.

    Args:
        commit_hash: Git commit hash
        repo_path: Path to the git repository

    Returns:
        ISO format date string, or None if error
    """
    try:
        result = subprocess.run(
            ["git", "-C", repo_path, "show", "-s", "--format=%cI", commit_hash],
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"❌ Error getting commit date: {e}")
        return None


def validate_commit_for_rosbag(rosbag_date: str, commit_hash: str, repo_path: str = TURTLE_INTERFACES_PATH) -> bool:
    """
    Validate that the resolved commit is reasonable for the rosbag date.

    Checks:
    - Commit date is before or close to rosbag date
    - Warns if commit is more than 7 days away from rosbag date

    Args:
        rosbag_date: ISO format date when rosbag was recorded
        commit_hash: Resolved commit hash
        repo_path: Path to the git repository

    Returns:
        True if valid, False if suspicious
    """
    try:
        commit_date_str = get_commit_date(commit_hash, repo_path)
        if not commit_date_str:
            return False

        # Parse dates and make them timezone-naive for comparison
        rosbag_dt = datetime.fromisoformat(rosbag_date).replace(tzinfo=None)
        commit_dt = datetime.fromisoformat(commit_date_str).replace(tzinfo=None)

        # Calculate difference in days
        diff_days = (rosbag_dt - commit_dt).days

        if diff_days < -1:
            print(f"⚠️  Warning: Commit is {abs(diff_days)} days AFTER rosbag date")
            print(f"   Rosbag: {rosbag_date}")
            print(f"   Commit: {commit_date_str[:19]}")
            return False
        elif diff_days > 7:
            print(f"⚠️  Warning: Commit is {diff_days} days before rosbag date")
            print(f"   Rosbag: {rosbag_date}")
            print(f"   Commit: {commit_date_str[:19]}")
            print(f"   This may indicate old interfaces were used")

        return True

    except (ValueError, TypeError) as e:
        print(f"❌ Error validating commit: {e}")
        return False


def checkout_commit(commit_hash: str, repo_path: str = TURTLE_INTERFACES_PATH) -> bool:
    """
    Checkout a specific commit in the turtle_interfaces repository.

    This is used for Phase 2 (Docker integration) to build with correct interfaces.

    Args:
        commit_hash: Git commit hash to checkout
        repo_path: Path to the git repository

    Returns:
        True if successful, False otherwise
    """
    try:
        subprocess.run(
            ["git", "-C", repo_path, "checkout", "--force", commit_hash],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✓ Checked out commit {commit_hash[:7]} in turtle_interfaces")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error checking out commit: {e}")
        return False


def get_current_branch(repo_path: str = TURTLE_INTERFACES_PATH) -> Optional[str]:
    """
    Get the current branch name of the repository.

    Args:
        repo_path: Path to the git repository

    Returns:
        Branch name, or None if detached HEAD or error
    """
    try:
        result = subprocess.run(
            ["git", "-C", repo_path, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            check=True
        )
        branch = result.stdout.strip()
        return branch if branch != "HEAD" else None
    except subprocess.CalledProcessError:
        return None


def reset_to_branch(branch: str = "main", repo_path: str = TURTLE_INTERFACES_PATH) -> bool:
    """
    Reset the repository to a specific branch.

    Args:
        branch: Branch name to reset to
        repo_path: Path to the git repository

    Returns:
        True if successful, False otherwise
    """
    try:
        subprocess.run(
            ["git", "-C", repo_path, "checkout", "--force", branch],
            capture_output=True,
            text=True,
            check=True
        )
        print(f"✓ Reset turtle_interfaces to {branch} branch")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error resetting to branch: {e}")
        return False

