#!/bin/bash
#
# ARISTURTLE — Rosbag Reprocessing (Docker wrapper)
#
# Runs reprocess_cli.py inside the rosbag-api container.
# All arguments are forwarded as-is.
#
# Usage:
#   ./scripts/reprocess.sh single 42
#   ./scripts/reprocess.sh single 42 --force-rebuild
#   ./scripts/reprocess.sh track-date 2024-05-21
#   ./scripts/reprocess.sh all
#   ./scripts/reprocess.sh failed
#   ./scripts/reprocess.sh failed --force-rebuild
#   ./scripts/reprocess.sh with-mat odom
#   ./scripts/reprocess.sh without-mat odom map velocity_control steering_control
#
# The container must be running (docker compose up -d).
#

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

CONTAINER="serverrosbag-rosbag-api-1"

# Verify container is running
if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER}$"; then
    echo -e "${RED}[ERROR]${NC} Container ${CONTAINER} is not running."
    echo -e "${YELLOW}Start it with:${NC} docker compose up -d"
    exit 1
fi

if [ $# -eq 0 ]; then
    echo -e "${YELLOW}Usage:${NC} $0 <command> [args...]"
    echo ""
    echo "Commands:"
    echo "  single <id> [--force-rebuild]     Reprocess a single rosbag by ID"
    echo "  track-date <YYYY-MM-DD>           Reprocess all rosbags on a date"
    echo "  all [--force-rebuild]             Reprocess ALL rosbags"
    echo "  failed [--force-rebuild]          Reprocess all failed rosbags"
    echo "  with-mat <type>...                Reprocess rosbags with specific mat files"
    echo "  without-mat <type>...             Reprocess rosbags missing mat files"
    echo ""
    echo "Mat types: odom, map, velocity_control, steering_control"
    exit 0
fi

echo -e "${GREEN}Running reprocess_cli in ${CONTAINER}...${NC}"
docker exec -it "$CONTAINER" \
    /bin/bash -c "source /opt/ros/humble/setup.bash && cd /app && python3 reprocess_cli.py $*"
