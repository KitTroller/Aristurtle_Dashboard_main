#!/bin/bash
#
# ARISTURTLE — Clear Database & Rosbags (Docker wrapper)
#
# Runs clear_database.py inside the rosbag-api container.
# This ensures correct permissions (files created by Docker are owned by root).
#
# Usage:
#   ./scripts/clear-database.sh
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

echo -e "${GREEN}Running clear_database in ${CONTAINER}...${NC}"
docker exec -it "$CONTAINER" \
    python3 -m src.database.clear_database
