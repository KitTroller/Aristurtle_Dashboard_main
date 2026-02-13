#!/bin/bash
#
# ARISTURTLE — Database Backup (Docker wrapper)
#
# Backs up both SQLite databases from inside the running containers.
# Backups are saved to ./backup/snapshots/ on the host (bind-mounted).
#
# Usage:
#   ./scripts/backup-databases.sh
#
# Cron example (daily at 2 AM):
#   0 2 * * * /path/to/serverRosbag/scripts/backup-databases.sh
#
# The rosbag-api container must be running.
#

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
GRAY='\033[0;90m'
NC='\033[0m'

run() {
  printf >&2 "${GRAY}$(pwd) >${NC} "
  printf >&2 "${YELLOW}"
  printf >&2 "%q " "$@"
  printf >&2 "${NC}\n"

  if ! "$@"; then
    local exit_code=$?
    echo -e >&2 "${RED}[ERROR]${NC} Command failed with exit code ${exit_code}: ${YELLOW}$1${NC}"
    return $exit_code
  fi
}

set -e

ROSBAG_CONTAINER="serverrosbag-rosbag-api-1"
GATEWAY_CONTAINER="serverrosbag-gateway-api-1"

# Resolve host paths
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${PROJECT_DIR}/backup/snapshots"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

run mkdir -p "$BACKUP_DIR"

ERRORS=0

# Backup rosbags database (inside rosbag-api container)
if docker ps --format '{{.Names}}' | grep -q "^${ROSBAG_CONTAINER}$"; then
    echo -e "${YELLOW}Backing up rosbags database...${NC}"
    BACKUP_FILE="${BACKUP_DIR}/rosbags_${TIMESTAMP}.db"
    run docker exec "$ROSBAG_CONTAINER" \
        sqlite3 /app/data/rosbags.db ".backup '/tmp/rosbags_backup.db'"
    run docker cp "${ROSBAG_CONTAINER}:/tmp/rosbags_backup.db" "$BACKUP_FILE"
    run docker exec "$ROSBAG_CONTAINER" rm /tmp/rosbags_backup.db
    echo -e "${GREEN}  -> ${BACKUP_FILE}${NC}"
else
    echo -e "${RED}[ERROR]${NC} Container ${ROSBAG_CONTAINER} is not running, skipping rosbags DB"
    ERRORS=$((ERRORS + 1))
fi

# Backup users database (inside gateway-api container)
if docker ps --format '{{.Names}}' | grep -q "^${GATEWAY_CONTAINER}$"; then
    echo -e "${YELLOW}Backing up users database...${NC}"
    BACKUP_FILE="${BACKUP_DIR}/users_${TIMESTAMP}.db"
    run docker exec "$GATEWAY_CONTAINER" \
        sqlite3 /app/data/users.db ".backup '/tmp/users_backup.db'"
    run docker cp "${GATEWAY_CONTAINER}:/tmp/users_backup.db" "$BACKUP_FILE"
    run docker exec "$GATEWAY_CONTAINER" rm /tmp/users_backup.db
    echo -e "${GREEN}  -> ${BACKUP_FILE}${NC}"
else
    echo -e "${RED}[ERROR]${NC} Container ${GATEWAY_CONTAINER} is not running, skipping users DB"
    ERRORS=$((ERRORS + 1))
fi

# Clean up old backups (keep last 30 days)
echo -e "${YELLOW}Cleaning backups older than 30 days...${NC}"
find "$BACKUP_DIR" -name "*.db" -mtime +30 -delete 2>/dev/null || true

if [ $ERRORS -eq 0 ]; then
    echo -e "${GREEN}Backup complete.${NC}"
else
    echo -e "${YELLOW}Backup completed with ${ERRORS} error(s).${NC}"
    exit 1
fi
