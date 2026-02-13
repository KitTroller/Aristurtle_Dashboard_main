# Rosbag Manager Backend
# Based on ros:humble (Ubuntu 22.04) for ROS2 tools (rosbag2, colcon, rclpy)
#
# ros2_ws/ is bind-mounted at runtime (not COPY'd) because:
# - turtle_interfaces is a git submodule that needs full history
#   (processing pipeline does git fetch/checkout at specific commits)
# - sbg_driver is built at first run and cached in build_cache/ (persistent bind mount)
# - SSH keys for GitLab are also mounted at runtime

FROM ros:humble

ENV DEBIAN_FRONTEND=noninteractive

# Install system dependencies + ROS2 packages needed to build sbg_ros2_driver
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-pip \
    python3-colcon-common-extensions \
    git \
    ssh \
    wget \
    sqlite3 \
    ros-humble-rtcm-msgs \
    ros-humble-nmea-msgs \
    ros-humble-tf2-geometry-msgs \
    && rm -rf /var/lib/apt/lists/*

# Install MCAP CLI (for db3 -> mcap conversion)
ARG MCAP_VERSION=v0.0.55
RUN wget -q -O /usr/local/bin/mcap \
    "https://github.com/foxglove/mcap/releases/download/releases/mcap-cli/${MCAP_VERSION}/mcap-linux-amd64" \
    && chmod +x /usr/local/bin/mcap

WORKDIR /app

# Install Python dependencies
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Install analyzeRB (Python script for ROS2 bag data extraction)
COPY helper_files/analyzeRosBag/analyzeRB /usr/local/bin/analyzeRB
RUN chmod +x /usr/local/bin/analyzeRB

# Trust bind-mounted git repos (owned by host user, not container root)
RUN git config --global --add safe.directory /ros2_ws/src/turtle_interfaces

# Copy backend source and CLI tools
COPY backend/src/ ./src/
COPY backend/reprocess_cli.py ./reprocess_cli.py

# Create package structure so reprocess_cli.py can import backend.src.*
RUN mkdir -p /app/backend && ln -s /app/src /app/backend/src && touch /app/backend/__init__.py

# Create directories for bind-mounted data
RUN mkdir -p /app/rosbags /app/build_cache

EXPOSE 8000

# Source ROS2 and start uvicorn
# ros2_ws/ is mounted at /ros2_ws/ (matching config.py path computation)
CMD ["/bin/bash", "-c", "source /opt/ros/humble/setup.bash && uvicorn src.main:app --host 0.0.0.0 --port 8000"]
