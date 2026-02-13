#!/bin/bash
#
# ARISTURTLE — Database Backup Script
#
# Backs up both SQLite databases using the .backup command
# (safe even while the databases are in use).
#
# Usage (host — default paths):
#   ./backup/backup_databases.sh
#
# Usage (Docker — override paths via env):
#   ROSBAG_DB=/app/data/rosbags.db USERS_DB=/app/data/users.db \
#     BACKUP_DIR=/app/backup/snapshots ./backup/backup_databases.sh
#
# Cron example (daily at 2 AM):
#   0 2 * * * /path/to/serverRosbag/backup/backup_databases.sh
#

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
GRAY='\033[0;90m'
NC='\033[0m'

# Execute command with visibility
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

# Resolve paths relative to this script (host defaults)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Database paths — override via environment for Docker
ROSBAG_DB="${ROSBAG_DB:-${PROJECT_DIR}/data/rosbags.db}"
USERS_DB="${USERS_DB:-${PROJECT_DIR}/gateway/data/users.db}"

# Backup destination — override via environment for Docker
BACKUP_DIR="${BACKUP_DIR:-${PROJECT_DIR}/backup/snapshots}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

run mkdir -p "$BACKUP_DIR"

ERRORS=0

# Backup rosbags database
if [ -f "$ROSBAG_DB" ]; then
    BACKUP_FILE="${BACKUP_DIR}/rosbags_${TIMESTAMP}.db"
    echo -e "${YELLOW}Backing up rosbags database...${NC}"
    run sqlite3 "$ROSBAG_DB" ".backup '${BACKUP_FILE}'"
    echo -e "${GREEN}  -> ${BACKUP_FILE}${NC}"
else
    echo -e "${YELLOW}  Rosbags database not found at ${ROSBAG_DB}, skipping${NC}"
fi

# Backup users database
if [ -f "$USERS_DB" ]; then
    BACKUP_FILE="${BACKUP_DIR}/users_${TIMESTAMP}.db"
    echo -e "${YELLOW}Backing up users database...${NC}"
    run sqlite3 "$USERS_DB" ".backup '${BACKUP_FILE}'"
    echo -e "${GREEN}  -> ${BACKUP_FILE}${NC}"
else
    echo -e "${YELLOW}  Users database not found at ${USERS_DB}, skipping${NC}"
fi

# Clean up old backups (keep last 30 days)
echo -e "${YELLOW}Cleaning backups older than 30 days...${NC}"
run find "$BACKUP_DIR" -name "*.db" -mtime +30 -delete

echo -e "${GREEN}Backup complete.${NC}"
