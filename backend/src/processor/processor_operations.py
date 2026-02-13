"""
Processing operations for rosbags.

This module defines the operations that can be run on rosbags during processing.
Uses a registry pattern for easy extension - add new operations by appending to
the OPERATIONS list.

Each operation:
- Takes a rosbag directory and source command
- Returns (success, message)
- Runs in a bash shell with the sourced ROS2 environment

Mission-based filtering:
- inspection: Skip all operations, mark as ready immediately
- All other missions: Run all operations with topic checking
"""

import os
import subprocess
import glob
import re
from dataclasses import dataclass
from typing import Callable, Tuple, List, Any, Union, Dict, Optional
from functools import partial
import shutil
from scipy.io import loadmat
import asyncio

from ..database.database import get_rosbag_by_directory_path, update_rosbag_directory_path


# =============================================================================
# Dynamic Profile Topic Loading
# =============================================================================

def load_profile_topics_from_analyzeRB() -> Dict[str, List[str]]:
    """
    Load profile topics dynamically from analyzeRB --list-profiles output.

    This avoids hardcoding topics and stays in sync with analyzeRB's configuration.

    Returns:
        Dict mapping profile name -> list of required topics
    """
    try:
        result = subprocess.run(
            ["analyzeRB", "--list-profiles"],
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode != 0:
            print(f"  [analyzeRB] Warning: --list-profiles failed (RC={result.returncode}), using empty profile topics")
            if result.stderr:
                stderr_lines = result.stderr.strip().split('\n')[:3]
                for line in stderr_lines:
                    print(f"    {line}")
            return {}

        return parse_analyzeRB_profiles(result.stdout)

    except subprocess.TimeoutExpired:
        print(f"  [analyzeRB] Warning: --list-profiles timed out, using empty profile topics")
        return {}
    except FileNotFoundError:
        print(f"  [analyzeRB] Warning: analyzeRB not found, using empty profile topics")
        return {}
    except Exception as e:
        print(f"  [analyzeRB] Warning: Failed to load profiles: {e}, using empty profile topics")
        return {}


def parse_analyzeRB_profiles(output: str) -> Dict[str, List[str]]:
    """
    Parse analyzeRB --list-profiles output to extract profile topics.

    Input format:
        🎯 VELOCITY_CONTROL
           Description: Velocity control analysis (actual vs desired)
           Topics (3): /odom, /control_info, /cmd

        🎯 STEERING_CONTROL
           Description: Steering system analysis and control performance
           Topics (3): /cmd, /bldc, /steering_actual

    Args:
        output: Raw output from analyzeRB --list-profiles

    Returns:
        Dict mapping profile name (lowercase) -> list of topics
    """
    profiles: Dict[str, List[str]] = {}
    current_profile: Optional[str] = None

    for line in output.split('\n'):
        # Detect profile header: 🎯 PROFILE_NAME
        profile_match = re.search(r'🎯\s+(\w+)', line)
        if profile_match:
            current_profile = profile_match.group(1).lower()
            continue

        # Extract topics: Topics (N): /topic1, /topic2, ...
        if current_profile:
            topics_match = re.search(r'Topics\s*\(\d+\):\s*(.+)', line)
            if topics_match:
                topics_str = topics_match.group(1)
                # Split by comma and strip whitespace
                topics = [t.strip() for t in topics_str.split(',')]
                profiles[current_profile] = topics
                current_profile = None  # Reset for next profile

    return profiles


# Load profile topics dynamically from analyzeRB at module import time
PROFILE_TOPICS: Dict[str, List[str]] = load_profile_topics_from_analyzeRB()

# Fallback to empty dict if loading failed (operations will skip topic checking)
if not PROFILE_TOPICS:
    print(f"  [processor_operations] Warning: Could not load profile topics from analyzeRB")
    print(f"  [processor_operations] Topic-based skipping will be disabled")


# =============================================================================
# Topic Checking Utilities
# =============================================================================

def get_bag_topic_info(rosbag_dir: str, source_cmd: str) -> Dict[str, int]:
    """
    Parse ros2 bag info output to get topic names and message counts.

    Args:
        rosbag_dir: Path to the rosbag directory
        source_cmd: Bash source command for ROS2 environment

    Returns:
        Dict mapping topic name -> message count
        Empty dict if parsing fails
    """
    db3_files = find_db3_files(rosbag_dir)
    if not db3_files:
        return {}

    db3_file = db3_files[0]
    cmd = f"{source_cmd} && ros2 bag info {db3_file}"

    try:
        result = subprocess.run(
            cmd,
            shell=True,
            executable="/bin/bash",
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode != 0:
            print(f"  [topic-check] ros2 bag info failed: {result.stderr[:200]}")
            return {}

        # Parse output to extract topics and counts
        # Format: "Topic: /topic_name | Type: msg_type | Count: 123 | ..."
        topics = {}
        for line in result.stdout.split('\n'):
            # Match lines like: "Topic: /odom | Type: nav_msgs/msg/Odometry | Count: 1523 |"
            match = re.search(r'Topic:\s*(/\S+)\s*\|.*Count:\s*(\d+)', line)
            if match:
                topic_name = match.group(1)
                count = int(match.group(2))
                topics[topic_name] = count

        return topics

    except subprocess.TimeoutExpired:
        print(f"  [topic-check] ros2 bag info timeout")
        return {}
    except Exception as e:
        print(f"  [topic-check] Error: {e}")
        return {}


def check_topics_exist(
    rosbag_dir: str,
    required_topics: List[str],
    source_cmd: str,
    profile_name: str
) -> Tuple[bool, str, Dict[str, int]]:
    """
    Check if all required topics exist and have messages > 0.

    Args:
        rosbag_dir: Path to the rosbag directory
        required_topics: List of topic names required for the profile
        source_cmd: Bash source command for ROS2 environment
        profile_name: Name of the profile (for logging)

    Returns:
        Tuple of (all_exist, message, topic_counts)
        - all_exist: True if all topics exist with messages > 0
        - message: Description of what's missing
        - topic_counts: Dict of topic -> count for required topics
    """
    all_topics = get_bag_topic_info(rosbag_dir, source_cmd)

    if not all_topics:
        return False, "Could not parse bag info", {}

    # Check each required topic
    found = {}
    missing = []
    zero_msgs = []

    for topic in required_topics:
        if topic in all_topics:
            count = all_topics[topic]
            found[topic] = count
            if count == 0:
                zero_msgs.append(topic)
        else:
            missing.append(topic)
            found[topic] = 0

    # Build result message
    if missing or zero_msgs:
        issues = []
        if missing:
            issues.append(f"missing: {', '.join(missing)}")
        if zero_msgs:
            issues.append(f"0 messages: {', '.join(zero_msgs)}")

        # Print detailed info
        print(f"  [topic-check] {profile_name} - Required topics check:")
        for topic in required_topics:
            count = all_topics.get(topic, 0)
            status = "OK" if topic in all_topics and count > 0 else "MISSING" if topic not in all_topics else "EMPTY"
            print(f"    {topic}: {count} messages [{status}]")

        return False, f"Topics not available ({'; '.join(issues)})", found

    return True, "All topics available", found
    

@dataclass
class ProcessingOperation:
    """
    Defines a processing operation to run on a rosbag.

    Attributes:
        name: Short identifier (e.g., "mcap_convert")
        description: Human-readable description for progress messages
        run: Function that executes the operation
             Args: (rosbag_dir, source_cmd) -> (success, message)
             Can be sync or async (handled by run_all_operations)
    """
    name: str
    description: str
    run: Callable[[str, str], Union[Tuple[bool, str], Any]]



async def run_all_operations(
    rosbag_dir: str,
    source_cmd: str,
    mission_type: Optional[str] = None,
    logger=None
) -> Tuple[bool, str]:
    """
    Run all registered operations on a rosbag.

    Args:
        rosbag_dir: Path to the rosbag directory
        source_cmd: Bash source command for ROS2 environment
        mission_type: Normalized mission type (e.g., 'acceleration', 'inspection')
        logger: Optional ProcessingLogger instance for structured logging

    Returns:
        Tuple of (all_success, error_message)
        - all_success: True if all operations succeeded
        - error_message: Empty if success, contains error details if failed

    Mission filtering:
        - inspection: Skip ALL operations, return success immediately
        - All other missions: Run all operations normally
    """
    # Skip all operations for inspection missions
    if mission_type == 'inspection':
        if logger:
            logger.info("Skipping all operations for inspection mission")
        else:
            print(f"  [mission-filter] Skipping all operations for inspection mission")
        return True, "Inspection mission - no operations required"

    for op in OPERATIONS:
        if logger:
            logger.info(f"Starting operation: {op.name}")

        # Run the operation
        result = op.run(rosbag_dir, source_cmd)

        # run_rosbag_info is async (has database operations)
        # handle async or normal functions with this statement
        if asyncio.iscoroutine(result):
            success, message = await result
        else:
            success, message = result

        if not success:
            error_msg = f"Operation '{op.name}' failed: {message}"
            if logger:
                logger.error(error_msg)
            return False, error_msg

        # Log skip vs success
        if logger:
            if "Skipped" in message or "skipped" in message:
                logger.warn(f"{message}")
            else:
                logger.info(f"{message}")

    return True, ""

def find_db3_files(rosbag_dir: str) -> List[str]:
    """
    Find all .db3 files in a rosbag directory.

    Handles the nested directory structure where rosbags are stored as:
    parent_dir/rosbag_name/rosbag_name/*.db3

    Args:
        rosbag_dir: Path to the rosbag directory (may be parent or nested)

    Returns:
        List of .db3 file paths
    """
    # First, try direct path
    pattern = os.path.join(rosbag_dir, "*.db3")
    files = glob.glob(pattern)

    if files:
        return files

    # If not found, look one level deeper (nested rosbag structure)
    pattern = os.path.join(rosbag_dir, "*", "*.db3")
    files = glob.glob(pattern)

    if files:
        return files

    # Also try recursive search as fallback
    pattern = os.path.join(rosbag_dir, "**", "*.db3")
    return glob.glob(pattern, recursive=True)


def run_mcap_convert(rosbag_dir: str, source_cmd: str) -> Tuple[bool, str]:
    """
    Convert rosbag .db3 files to .mcap format.

    The mcap convert command requires ROS2 message types to be sourced.
    Output .mcap file is placed in the rosbag directory.

    Args:
        rosbag_dir: Path to the rosbag directory (flat structure)
        source_cmd: Bash source command for ROS2 environment

    Returns:
        Tuple of (success, message)
    """
    db3_files = find_db3_files(rosbag_dir)

    if not db3_files:
        return False, "No .db3 files found in rosbag directory"

    # Convert the first (main) .db3 file - use absolute path
    db3_file = os.path.abspath(db3_files[0])

    # Output .mcap to rosbag directory (flat structure)
    rosbag_dir = os.path.abspath(rosbag_dir)
    mcap_filename = os.path.basename(db3_file).replace(".db3", ".mcap")
    mcap_file = os.path.join(rosbag_dir, mcap_filename)

    # Get the directory containing the .db3 file for sourcing
    actual_dir = os.path.dirname(db3_file)

    # Build the command with absolute paths
    cmd = f"{source_cmd} && mcap convert {db3_file} {mcap_file}"

    try:
        result = subprocess.run(
            cmd,
            shell=True,
            executable="/bin/bash",
            capture_output=True,
            text=True,
            timeout=600,  # 10 minute timeout for large bags
            cwd=actual_dir  # Run from the directory containing .db3
        )

        if result.returncode != 0:
            error = result.stderr.strip() if result.stderr else result.stdout.strip()
            return False, f"mcap convert failed: {error[:300]}"

        if not os.path.exists(mcap_file):
            return False, "mcap convert completed but output file not found"

        return True, f"Converted to {os.path.basename(mcap_file)}"

    except subprocess.TimeoutExpired:
        return False, "mcap convert timeout after 10 minutes"
    except Exception as e:
        return False, f"mcap convert error: {e}"


def get_actual_rosbag_dir(rosbag_dir: str) -> str:
    """
    Get the actual rosbag directory containing .db3 files.

    Handles nested structure: parent/rosbag_name/rosbag_name/

    Args:
        rosbag_dir: Path that may be parent or actual rosbag dir

    Returns:
        Absolute path to directory containing .db3 files
    """
    rosbag_dir = os.path.abspath(rosbag_dir)

    # Check if .db3 files exist directly
    if glob.glob(os.path.join(rosbag_dir, "*.db3")):
        return rosbag_dir

    # Check one level deeper
    subdirs = [d for d in glob.glob(os.path.join(rosbag_dir, "*"))
               if os.path.isdir(d)]

    for subdir in subdirs:
        if glob.glob(os.path.join(subdir, "*.db3")):
            return subdir

    # Fallback to original
    return rosbag_dir


def run_analyzeRB(rosbag_dir: str, source_cmd: str, profile: str) -> Tuple[bool, str]:
    """
    Run analyzeRB with a specific profile.

    Generates {profile}.mat file in the rosbag directory.
    Checks if required topics exist before running - skips gracefully if missing.

    Args:
        rosbag_dir: Path to the rosbag directory (flat structure)
        source_cmd: Bash source command for ROS2 environment
        profile: analyzeRB builtin profile

    Returns:
        Tuple of (success, message)
        - Returns (True, "Skipped: ...") if topics missing (NOT a failure)
        - Returns (False, "...") only on actual errors
    """
    rosbag_dir = os.path.abspath(rosbag_dir)

    # Check if this profile has topic requirements
    if profile in PROFILE_TOPICS:
        required_topics = PROFILE_TOPICS[profile]
        topics_ok, topics_msg, topic_counts = check_topics_exist(
            rosbag_dir, required_topics, source_cmd, profile
        )

        if not topics_ok:
            # Skip gracefully - this is NOT a failure
            print(f"  [analyzeRB] Skipping {profile}: {topics_msg}")
            return True, f"Skipped {profile}.mat: {topics_msg}"

    # Get the actual rosbag directory with .db3 files
    actual_rosbag_dir = get_actual_rosbag_dir(rosbag_dir)

    # Output .mat file to rosbag directory (flat structure)
    output_file = os.path.join(rosbag_dir, f"{profile}.mat")

    # Build the command - analyzeRB expects folder path with trailing slash
    # Output file uses absolute path to ensure it goes to parent directory
    cmd = f"{source_cmd} && analyzeRB {actual_rosbag_dir}/ -p {profile}"

    try:
        result = subprocess.run(
            cmd,
            shell=True,
            executable="/bin/bash",
            capture_output=True,
            text=True,
            timeout=600,  # 10 minute timeout
            cwd=rosbag_dir  # Run from parent dir
        )

        if result.returncode != 0:
            error = result.stderr.strip() if result.stderr else result.stdout.strip()
            # Some errors may be warnings, check if file exists
            if not os.path.exists(output_file):
                return False, f"analyzeRB failed: {error[:300]}"

        if not os.path.exists(output_file):
            return False, "analyzeRB completed but output file not found"

        return True, f"Generated {profile}.mat"

    except subprocess.TimeoutExpired:
        return False, "analyzeRB timeout after 10 minutes"
    except Exception as e:
        return False, f"analyzeRB error: {e}"


def run_map(rosbag_dir: str, source_cmd: str) -> Tuple[bool, str]:
    """
    Run map analysis only if /map topic is available.

    Uses unified topic checking - delegates to run_analyzeRB which handles
    the topic check via PROFILE_TOPICS.

    Returns:
        Tuple of (success, message)
    """
    # run_analyzeRB now handles topic checking via PROFILE_TOPICS
    # It will skip gracefully if /map topic is missing
    return run_analyzeRB(rosbag_dir, source_cmd, "map")

async def run_rosbag_info(rosbag_dir: str, source_cmd: str) -> Tuple[bool, str]:
    """
    Run rosbag_info analysis.

    - Checks if required topics exist (/control_info, /mission_status)
    - If missing, skips gracefully (finished_status defaults to False)
    - If available, runs analyzeRB and reads mission_status

    Returns:
        Tuple of (success, message)
        - success: Always True (skipping is not a failure)
        - message: Status message
    """
    success, message = run_analyzeRB(rosbag_dir, source_cmd, "rosbag_info")

    # Check if it was skipped due to missing topics
    if "Skipped" in message:
        # Not a failure - just couldn't determine finished_status
        # finished_status will default to False in get_finished_status()
        return True, f"{message} (finished_status defaulting to False)"

    if not success:
        # Actual error during analyzeRB execution
        return False, f"rosbag_info analysis failed: {message}"

    # Successfully generated rosbag_info.mat - check mission status
    finished_status = get_finished_status(rosbag_dir)
    if finished_status:
        return True, "Mission FINISHED"
    else:
        return True, "Mission NOT FINISHED"


def get_finished_status(rosbag_dir: str) -> bool:
    """
    Read finished_status from rosbag_info.mat.

    Called after run_all_operations completes to get the finished_status
    determined by rosbag_info analysis.

    Args:
        rosbag_dir: Path to the rosbag directory

    Returns:
        True if mission was FINISHED, False otherwise
    """
    rosbag_info_mat = os.path.join(rosbag_dir, "rosbag_info.mat")

    if not os.path.exists(rosbag_info_mat):
        return False

    try:
        mat_data = loadmat(rosbag_info_mat)
        if 'mission_status_mission_status' in mat_data:
            mission_status = mat_data['mission_status_mission_status'][0]
            return mission_status == 'FINISHED'
    except (ImportError, Exception):
        pass

    return False


# Registry of all processing operations
# Order matters - operations run in sequence
OPERATIONS: List[ProcessingOperation] = [
    ProcessingOperation(
        name="mcap_convert",
        description="Converting to mcap format...",
        run=run_mcap_convert
    ),
    ProcessingOperation(
        name="rosbag_info",
        description="Analyzing rosbag info...",
        run=run_rosbag_info
    ),
    ProcessingOperation(
        name="velocity_control",
        description="Analyzing velocity control...",
        run=partial(run_analyzeRB, profile="velocity_control")
    ),
    ProcessingOperation(
        name="steering_control",
        description="Analyzing steering control...",
        run=partial(run_analyzeRB, profile="steering_control")
    ),
    ProcessingOperation(
        name="odom",
        description="Analyzing odom...",
        run=partial(run_analyzeRB, profile="odom")
    ),
    ProcessingOperation(
        name="map",
        description="Analyzing map...",
        run=run_map
    ),
]

# -------------------------------------------- #
# UNUSED

def run_single_operation(
    operation_name: str,
    rosbag_dir: str,
    source_cmd: str
) -> Tuple[bool, str]:
    """
    Run a specific operation by name.

    Args:
        operation_name: Name of the operation to run
        rosbag_dir: Path to the rosbag directory
        source_cmd: Bash source command for ROS2 environment

    Returns:
        Tuple of (success, message)
    """
    for op in OPERATIONS:
        if op.name == operation_name:
            return op.run(rosbag_dir, source_cmd)

    return False, f"Unknown operation: {operation_name}"


def list_operations() -> List[dict]:
    """
    List all registered operations.

    Returns:
        List of dicts with name and description for each operation
    """
    return [
        {"name": op.name, "description": op.description}
        for op in OPERATIONS
    ]


# ============================================================================
# Extend with new operations by adding to OPERATIONS list
# ============================================================================
#
# Example: Adding a new operation
#
# def run_custom_analysis(rosbag_dir: str, source_cmd: str) -> Tuple[bool, str, Optional[str]]:
#     """Custom analysis operation."""
#     output_file = os.path.join(rosbag_dir, "custom_analysis.json")
#     cmd = f"{source_cmd} && custom_tool {rosbag_dir} -o {output_file}"
#     ...
#     return True, "Custom analysis complete", output_file
#
# OPERATIONS.append(ProcessingOperation(
#     name="custom_analysis",
#     description="Running custom analysis...",
#     run=run_custom_analysis
# ))
