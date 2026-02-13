"""
Main FastAPI server for the Rosbag Manager.

This is the entry point of our backend. It defines all the API endpoints
that the frontend can call to upload, list, and delete rosbags.
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Form, BackgroundTasks, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from typing import List
import os
import zipfile
import io
import mimetypes

from .processor.processor import process_all_pending
from .database.models import RosbagMetadata
from .database.database import init_database, get_all_rosbags, get_rosbag_by_id, delete_rosbag
from .upload_operations.upload import handle_archive_upload, handle_directory_upload, is_archive_file
from .config import ROSBAG_STORAGE_DIR, MAX_UPLOAD_SIZE_BYTES, MAX_UPLOAD_SIZE_GB, ALLOWED_ORIGINS
from .analysis import router as analysis_router
from .reprocess import router as reprocess_router
from .jwt_middleware import JWTAuthMiddleware

# Create FastAPI app
app = FastAPI(
    title="Rosbag Manager API",
    description="API for managing ROS2 rosbags with git commit tracking",
    version="1.0.0"
)

# CORS — configurable via ALLOWED_ORIGINS env var (default "*" for dev)
_origins = ["*"] if ALLOWED_ORIGINS == "*" else [o.strip() for o in ALLOWED_ORIGINS.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Range", "Accept-Ranges", "Content-Length"],
)

# JWT authentication (skipped when JWT_SECRET is empty — local dev)
app.add_middleware(JWTAuthMiddleware)

# Register analysis endpoints
app.include_router(analysis_router)

# Register reprocessing endpoints
app.include_router(reprocess_router)


@app.on_event("startup")
async def startup_event():
    """
    This function runs when the server starts.
    It initializes the database.
    """
    await init_database()
    print("✓ Database initialized")
    print(f"✓ Rosbag storage directory: {os.path.abspath(ROSBAG_STORAGE_DIR)}")


@app.get("/")
async def root():
    """
    Root endpoint - just a simple health check.
    """
    return {
        "message": "Rosbag Manager API",
        "status": "running",
        "endpoints": {
            "upload": "POST /api/upload",
            "list": "GET /api/rosbags",
            "get": "GET /api/rosbag/{id}",
            "delete": "DELETE /api/rosbag/{id}",
            "download": "GET /api/rosbag/{id}/download",
            "file": "GET /api/rosbag/{id}/file/{filename}"
        }
    }


@app.post("/api/upload")
async def upload_rosbag(
    files: List[UploadFile] = File(...),
    background_tasks: BackgroundTasks = None
):
    """
    Upload rosbag(s) and/or params folder(s).

    Supports:
    1. Directory upload: Single rosbag or params directory (webkitdirectory)
    2. Bulk directory: Folder containing multiple rosbags/params subdirectories
    3. Archive upload: .zip/.tar.gz containing rosbags and/or params

    Processing is only triggered when rosbags are uploaded (not for params-only).

    Returns:
        - RosbagUploadResponse for single directory upload
        - BulkUploadResponse for bulk/archive uploads
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    # Enforce upload size limit
    total_size = sum(f.size or 0 for f in files)
    if total_size > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Upload too large ({total_size / (1024**3):.1f} GB). Maximum allowed: {MAX_UPLOAD_SIZE_GB} GB",
        )

    # Debug logging
    print(f"📤 Upload received: {len(files)} file(s)")
    for i, f in enumerate(files):
        print(f"  File {i}: {f.filename}")

    # Detect upload type: Archive file (.zip or .tar.gz) or directory
    if len(files) == 1 and is_archive_file(files[0]):
        print(f"🗜️  Detected archive upload: {files[0].filename}")
        result = await handle_archive_upload(files[0])
    else:
        print(f"📁 Detected directory upload: {len(files)} files")
        result = await handle_directory_upload(files)

    # Trigger processing only if rosbags were uploaded (not for params-only)
    # Params uploads produce responses with "Params uploaded" in the message
    needs_processing = _upload_contains_rosbags(result)
    if background_tasks and needs_processing:
        print("🔄 Scheduling background processing...")
        background_tasks.add_task(process_all_pending)

    return result


def _upload_contains_rosbags(result) -> bool:
    """Check if an upload result contains rosbag uploads that need processing."""
    from .database.models import RosbagUploadResponse, BulkUploadResponse

    if isinstance(result, RosbagUploadResponse):
        # Single upload — params have "Params uploaded" in message
        return "Params uploaded" not in result.message

    if isinstance(result, BulkUploadResponse):
        # Bulk upload — check if any success is a rosbag (not params)
        return any(
            "Params uploaded" not in s.message
            for s in result.successes
        )

    return True


@app.get("/api/rosbags", response_model=List[RosbagMetadata])
async def list_rosbags():
    """
    Get a list of all rosbags.

    Returns:
        List of all rosbag metadata, sorted by upload time (newest first)
    """
    return await get_all_rosbags()


@app.get("/api/rosbag/{rosbag_id}", response_model=RosbagMetadata)
async def get_rosbag(rosbag_id: int):
    """
    Get details of a specific rosbag.

    Args:
        rosbag_id: The ID of the rosbag

    Returns:
        Rosbag metadata

    Raises:
        404 if rosbag not found
    """
    rosbag = await get_rosbag_by_id(rosbag_id)
    if not rosbag:
        raise HTTPException(status_code=404, detail="Rosbag not found")
    return rosbag


@app.delete("/api/rosbag/{rosbag_id}")
async def delete_rosbag_endpoint(rosbag_id: int):
    """
    Delete a rosbag.

    This removes both the database record and the file from disk.

    Args:
        rosbag_id: The ID of the rosbag to delete

    Returns:
        Success message

    Raises:
        404 if rosbag not found
    """
    success = await delete_rosbag(rosbag_id)
    if not success:
        raise HTTPException(status_code=404, detail="Rosbag not found")
    return {"message": "Rosbag deleted successfully"}


@app.get("/api/rosbag/{rosbag_id}/download")
async def download_rosbag(rosbag_id: int):
    """
    Download a rosbag directory as a zip file.

    Args:
        rosbag_id: The ID of the rosbag to download

    Returns:
        A zip file containing the rosbag directory

    Raises:
        404 if rosbag not found
    """
    rosbag = await get_rosbag_by_id(rosbag_id)
    if not rosbag:
        raise HTTPException(status_code=404, detail="Rosbag not found")

    if not os.path.exists(rosbag.directory_path):
        raise HTTPException(status_code=404, detail="Rosbag directory not found on disk")

    # Create zip file in memory
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        # Walk through directory and add all files to zip
        for root, dirs, files in os.walk(rosbag.directory_path):
            for file in files:
                file_path = os.path.join(root, file)
                # Calculate relative path for the zip archive
                arcname = os.path.relpath(file_path, rosbag.directory_path)
                # Add file to zip with directory structure
                arcname = os.path.join(rosbag.filename, arcname)
                zip_file.write(file_path, arcname)

    # Seek to beginning of buffer
    zip_buffer.seek(0)

    # Return as streaming response
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={rosbag.filename}.zip"}
    )


@app.get("/api/rosbag/{rosbag_id}/file/{filename}")
async def get_rosbag_file(rosbag_id: int, filename: str, request: Request):
    """
    Get a specific file from a rosbag directory.

    Supports range requests for streaming/seeking (required by Foxglove for MCAP files).

    Args:
        rosbag_id: The ID of the rosbag
        filename: The filename to retrieve (e.g., "rosbag_0.mcap", "velocity_control.mat")

    Returns:
        The file with appropriate headers for streaming

    Raises:
        404 if rosbag or file not found
        400 if filename contains path traversal
    """
    # Security: prevent path traversal
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    rosbag = await get_rosbag_by_id(rosbag_id)
    if not rosbag:
        raise HTTPException(status_code=404, detail="Rosbag not found")

    file_path = os.path.join(rosbag.directory_path, filename)

    # Security: verify file is within rosbag directory
    real_file_path = os.path.realpath(file_path)
    real_dir_path = os.path.realpath(rosbag.directory_path)
    if not real_file_path.startswith(real_dir_path):
        raise HTTPException(status_code=400, detail="Invalid filename")

    if not os.path.exists(file_path) or not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    file_size = os.path.getsize(file_path)
    content_type, _ = mimetypes.guess_type(filename)
    if content_type is None:
        content_type = "application/octet-stream"

    # Handle range requests (for seeking in Foxglove)
    range_header = request.headers.get("range")

    if range_header:
        # Parse range header: "bytes=start-end"
        try:
            range_spec = range_header.replace("bytes=", "")
            range_parts = range_spec.split("-")
            start = int(range_parts[0]) if range_parts[0] else 0
            end = int(range_parts[1]) if range_parts[1] else file_size - 1
        except (ValueError, IndexError):
            raise HTTPException(status_code=416, detail="Invalid range header")

        # Validate range
        if start >= file_size or end >= file_size or start > end:
            raise HTTPException(
                status_code=416,
                detail="Range not satisfiable",
                headers={"Content-Range": f"bytes */{file_size}"}
            )

        content_length = end - start + 1

        def iter_file_range():
            with open(file_path, "rb") as f:
                f.seek(start)
                remaining = content_length
                while remaining > 0:
                    chunk_size = min(8192, remaining)
                    data = f.read(chunk_size)
                    if not data:
                        break
                    remaining -= len(data)
                    yield data

        return StreamingResponse(
            iter_file_range(),
            status_code=206,
            media_type=content_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(content_length),
            }
        )
    else:
        # Full file request
        def iter_file():
            with open(file_path, "rb") as f:
                while chunk := f.read(8192):
                    yield chunk

        return StreamingResponse(
            iter_file(),
            media_type=content_type,
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(file_size),
            }
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
