#!/bin/bash
# Test runner that correctly sets up ROS environment for backend tests

set -e

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR"
SRC_DIR="$BACKEND_DIR/src"

# Source ROS environment (required for rclpy, rosbag2_py, etc.)
source /opt/ros/humble/setup.bash 2>/dev/null || true

# Source ROS2 workspace if available
source "$SCRIPT_DIR/../ros2_ws/install/setup.bash" 2>/dev/null || true

# Export PYTHONPATH to include src directory
export PYTHONPATH="$SRC_DIR:${PYTHONPATH:-}"

echo "=========================================="
echo "Backend Test Runner"
echo "=========================================="
echo "BACKEND_DIR: $BACKEND_DIR"
echo "SRC_DIR: $SRC_DIR"
echo "PYTHONPATH: $PYTHONPATH"
echo "=========================================="

# Run pytest with the correct environment
exec python3 -m pytest "$@" -v --tb=short
