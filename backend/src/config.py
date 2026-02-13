"""
Central configuration for all paths in the rosbag server backend.

All paths are computed relative to this file's location using __file__,
so they work correctly regardless of the current working directory.

Directory structure:
    Rosbag-Server-Database/          <- PROJECT_DIR
    +-- ros2_ws/
    |   +-- src/turtle_interfaces/
    +-- backend/                      <- BACKEND_DIR
        +-- rosbags/
        +-- rosbags.db
        +-- build_cache/
        +-- .last_git_pull
        +-- src/
            +-- config.py            <- THIS FILE
"""

import os

# JWT (shared secret with gateway for token validation)
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
JWT_COOKIE_NAME = "aristurtle_token"

# Upload limits
MAX_UPLOAD_SIZE_GB = float(os.getenv("MAX_UPLOAD_SIZE_GB", "10"))
MAX_UPLOAD_SIZE_BYTES = int(MAX_UPLOAD_SIZE_GB * 1024 * 1024 * 1024)

# CORS (comma-separated origins, or "*" to allow all)
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*")

# Anchor paths computed from this file's location
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))  # backend/src/
BACKEND_DIR = os.path.dirname(_THIS_DIR)                 # backend/
PROJECT_DIR = os.path.dirname(BACKEND_DIR)               # Rosbag-Server-Database/

# Database (env override for Docker — avoids file-mount issues)
DATABASE_PATH = os.getenv("DATABASE_PATH", os.path.join(BACKEND_DIR, "rosbags.db"))
BACKUP_DB_PATH = os.path.join(BACKEND_DIR, "rosbags.db.backup")
BACKUP_JSON_PATH = os.path.join(BACKEND_DIR, "rosbags_backup.json")

# Rosbag storage
ROSBAG_STORAGE_DIR = os.path.join(BACKEND_DIR, "rosbags")

# Build cache
BUILD_CACHE_PATH = os.path.join(BACKEND_DIR, "build_cache")

# Static sbg_driver cache (built once, reused across all commits)
SBG_CACHE_PATH = os.path.join(BUILD_CACHE_PATH, "_sbg_driver")

# Git pull cache
CACHE_FILE = os.path.join(BACKEND_DIR, ".last_git_pull")

# ROS2 workspace paths (env override for Docker — computed path works by coincidence)
ROS2_WORKSPACE_PATH = os.getenv("ROS2_WORKSPACE_PATH", os.path.join(PROJECT_DIR, "ros2_ws"))
TURTLE_INTERFACES_PATH = os.path.join(ROS2_WORKSPACE_PATH, "src", "turtle_interfaces")
