"""
Data models for the rosbag manager.

This file defines the structure of data we store about each rosbag.
"""

from pydantic import BaseModel
from typing import Optional, List, Literal
from datetime import datetime


# Valid states for rosbag processing pipeline
RosbagState = Literal["pending", "processing", "ready", "failed"]


class RosbagMetadata(BaseModel):
    """
    Represents metadata about a single rosbag directory.

    Attributes:
        id: Unique identifier (auto-generated)
        filename: Original directory name of the rosbag
        git_commit: Full git commit hash (40-char, from turtle_interfaces)
        upload_time: When the rosbag was uploaded (ISO format)
        rosbag_date: When the rosbag was recorded (parsed from name, ISO format)
        mission_type: Type of mission (normalized: acceleration, skidpad, autoX, etc.)
        car: Which car was used (Thetis, Persephone, Calypso, Rhea)
        academic_year: Academic year span (e.g., "2024-2025")
        total_size: Total size of rosbag directory in bytes
        directory_path: Where the rosbag directory is stored on disk
        state: Processing state (pending, processing, ready, failed)
        error_message: Error details when state is "failed"
        finished_status: True if rosbag processing completed successfully (FINISHED mission)
        failed: True if rosbag processing failed
    """
    id: Optional[int] = None
    filename: str
    git_commit: Optional[str] = None
    upload_time: str
    rosbag_date: Optional[str] = None
    mission_type: Optional[str] = None
    car: Optional[str] = None
    academic_year: Optional[str] = None
    total_size: int
    directory_path: str
    state: RosbagState = "pending"
    error_message: Optional[str] = None
    finished_status: bool = False
    failed: bool = False
    has_odom_mat: bool = False
    has_velocity_control_mat: bool = False
    has_steering_control_mat: bool = False
    has_map_mat: bool = False
    has_params: bool = False


class RosbagUploadResponse(BaseModel):
    """
    Response after successfully uploading a rosbag.
    """
    id: int
    message: str
    filename: str
    git_commit: str


class UploadFailure(BaseModel):
    """
    Information about a failed rosbag upload.
    """
    filename: str
    error: str


class BulkUploadResponse(BaseModel):
    """
    Response after uploading multiple rosbags (from ZIP file).
    """
    total: int
    successful: int
    failed: int
    successes: List[RosbagUploadResponse]
    failures: List[UploadFailure]
