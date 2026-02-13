#!/bin/bash
#
# ARISTURTLE — Run Backend Tests (Docker wrapper)
#
# Runs pytest inside the rosbag-api container.
# All arguments are forwarded to pytest.
#
# Usage:
#   ./scripts/run-tests.sh                          # run all tests
#   ./scripts/run-tests.sh -v                       # verbose
#   ./scripts/run-tests.sh tests/test_database.py   # specific test file
#   ./scripts/run-tests.sh -k "test_upload"         # by test name
#   ./scripts/run-tests.sh --list                    # list all tests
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

# Check if pytest is installed in the container
if ! docker exec "$CONTAINER" python3 -c "import pytest" 2>/dev/null; then
    echo -e "${YELLOW}Installing pytest in container (first run only)...${NC}"
    docker exec "$CONTAINER" pip install pytest pytest-asyncio httpx 2>/dev/null
fi

# Handle --list flag
if [ "$1" = "--list" ]; then
    echo -e "${GREEN}Listing tests in ${CONTAINER}...${NC}"
    docker exec -it "$CONTAINER" \
        /bin/bash -c "source /opt/ros/humble/setup.bash && cd /app && python3 -m pytest tests/ --collect-only -q"
    exit $?
fi

echo -e "${GREEN}Running tests in ${CONTAINER}...${NC}"
docker exec -it "$CONTAINER" \
    /bin/bash -c "source /opt/ros/humble/setup.bash && cd /app && python3 -m pytest tests/ $*"
