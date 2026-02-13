"""
Database operations for the rosbag manager.

This file handles all interactions with the SQLite database.
SQLite is a lightweight database stored in a single file (rosbags.db).
"""

import aiosqlite
from typing import List, Optional
from .models import RosbagMetadata
from ..config import DATABASE_PATH, ROSBAG_STORAGE_DIR
import os


async def init_database():
    """
    Initialize the database and create the rosbags table if it doesn't exist.

    This function is called when the server starts.
    It creates a table with columns for all our rosbag metadata.

    For backwards compatibility, this will migrate old schema to new schema.
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        # Check if table exists and what columns it has
        cursor = await db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rosbags'")
        table_exists = await cursor.fetchone()

        if not table_exists:
            # Create new table with updated schema
            await db.execute("""
                CREATE TABLE rosbags (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    git_commit TEXT,
                    upload_time TEXT NOT NULL,
                    rosbag_date TEXT,
                    mission_type TEXT,
                    car TEXT,
                    academic_year TEXT,
                    total_size INTEGER NOT NULL,
                    directory_path TEXT NOT NULL,
                    state TEXT DEFAULT 'pending',
                    error_message TEXT,
                    finished_status BOOLEAN DEFAULT FALSE,
                    failed BOOLEAN DEFAULT FALSE,
                    has_odom_mat BOOLEAN DEFAULT FALSE,
                    has_velocity_control_mat BOOLEAN DEFAULT FALSE,
                    has_steering_control_mat BOOLEAN DEFAULT FALSE,
                    has_map_mat BOOLEAN DEFAULT FALSE,
                    has_params BOOLEAN DEFAULT FALSE
                )
            """)

            # Create indexes for frequently queried columns
            await db.execute("CREATE INDEX IF NOT EXISTS idx_filename ON rosbags(filename)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_car ON rosbags(car)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_academic_year ON rosbags(academic_year)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_mission_type ON rosbags(mission_type)")
        else:
            # Check if we need to migrate from old schema
            cursor = await db.execute("PRAGMA table_info(rosbags)")
            columns = [row[1] for row in await cursor.fetchall()]

            # Migration 1: file_path -> directory_path (from initial prototype)
            if 'file_path' in columns:
                print("⚠️  Migrating database from prototype schema...")

                # Create new table
                await db.execute("""
                    CREATE TABLE rosbags_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        filename TEXT NOT NULL,
                        git_commit TEXT,
                        upload_time TEXT NOT NULL,
                        rosbag_date TEXT,
                        mission_type TEXT,
                        car TEXT,
                        academic_year TEXT,
                        total_size INTEGER NOT NULL,
                        directory_path TEXT NOT NULL,
                    )
                """)

                # Copy data from old table to new (map old columns to new)
                await db.execute("""
                    INSERT INTO rosbags_new (id, filename, upload_time, total_size, directory_path)
                    SELECT id, filename, upload_time, file_size, file_path
                    FROM rosbags
                """)

                # Drop old table and rename new one
                await db.execute("DROP TABLE rosbags")
                await db.execute("ALTER TABLE rosbags_new RENAME TO rosbags")

                print("✓ Database migration complete (prototype → current)")

            # Migration 2: Add car and academic_year columns if missing
            elif 'car' not in columns or 'academic_year' not in columns:
                print("⚠️  Adding car and academic_year columns...")

                if 'car' not in columns:
                    await db.execute("ALTER TABLE rosbags ADD COLUMN car TEXT")
                    print("  ✓ Added 'car' column")

                if 'academic_year' not in columns:
                    await db.execute("ALTER TABLE rosbags ADD COLUMN academic_year TEXT")
                    print("  ✓ Added 'academic_year' column")

                print("✓ Schema update complete")

            # Migration 3: Add state error_message columns
            if 'state' not in columns:
                print("⚠️  Adding state indicator columns...")

                await db.execute("ALTER TABLE rosbags ADD COLUMN state TEXT DEFAULT 'pending'")
                print("  ✓ Added 'state' column")

                await db.execute("ALTER TABLE rosbags ADD COLUMN error_message TEXT")
                print("  ✓ Added 'error_message' column")

                # Set existing rosbags to 'pending' state
                await db.execute("UPDATE rosbags SET state = 'pending' WHERE state IS NULL")
                print("  ✓ Set existing rosbags to 'pending' state")

                print("✓ State indicator migration complete")

            # Migration 4: Add finished_status and failed columns
            if 'finished_status' not in columns:
                print("⚠️  Adding finished_status and failed columns...")
                await db.execute("ALTER TABLE rosbags ADD COLUMN finished_status BOOLEAN DEFAULT FALSE")
                print("  ✓ Added 'finished_status' column")

            if 'failed' not in columns:
                await db.execute("ALTER TABLE rosbags ADD COLUMN failed BOOLEAN DEFAULT FALSE")
                print("  ✓ Added 'failed' column")

            print("✓ finished_status/failed migration complete")

            # Migration 5: Add mat file tracking columns
            mat_columns = {
                'has_odom_mat': 'BOOLEAN DEFAULT FALSE',
                'has_velocity_control_mat': 'BOOLEAN DEFAULT FALSE',
                'has_steering_control_mat': 'BOOLEAN DEFAULT FALSE',
                'has_map_mat': 'BOOLEAN DEFAULT FALSE',
            }
            added_mat_cols = False
            for col_name, col_type in mat_columns.items():
                if col_name not in columns:
                    await db.execute(f"ALTER TABLE rosbags ADD COLUMN {col_name} {col_type}")
                    print(f"  ✓ Added '{col_name}' column")
                    added_mat_cols = True
            if added_mat_cols:
                print("✓ Mat file tracking migration complete")

            # Migration 6: Add has_params column
            if 'has_params' not in columns:
                await db.execute("ALTER TABLE rosbags ADD COLUMN has_params BOOLEAN DEFAULT FALSE")
                print("  ✓ Added 'has_params' column")
                print("✓ Params tracking migration complete")

            # Re-fetch columns after potential migration
            cursor = await db.execute("PRAGMA table_info(rosbags)")
            columns = [row[1] for row in await cursor.fetchall()]

        # Ensure indexes exist (for both new and migrated databases)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_filename ON rosbags(filename)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_car ON rosbags(car)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_academic_year ON rosbags(academic_year)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_mission_type ON rosbags(mission_type)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_state ON rosbags(state)")

        await db.commit()


async def add_rosbag(metadata: RosbagMetadata) -> int:
    """
    Add a new rosbag to the database.

    Args:
        metadata: RosbagMetadata object containing all info about the rosbag

    Returns:
        The ID of the newly inserted rosbag
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO rosbags (filename, git_commit, upload_time, rosbag_date,
                               mission_type, car, academic_year, total_size, directory_path,
                               state, error_message, finished_status, failed,
                               has_odom_mat, has_velocity_control_mat,
                               has_steering_control_mat, has_map_mat, has_params)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            metadata.filename,
            metadata.git_commit,
            metadata.upload_time,
            metadata.rosbag_date,
            metadata.mission_type,
            metadata.car,
            metadata.academic_year,
            metadata.total_size,
            metadata.directory_path,
            metadata.state,
            metadata.error_message,
            metadata.finished_status,
            metadata.failed,
            metadata.has_odom_mat,
            metadata.has_velocity_control_mat,
            metadata.has_steering_control_mat,
            metadata.has_map_mat,
            metadata.has_params
        ))
        await db.commit()
        return cursor.lastrowid


async def get_all_rosbags() -> List[RosbagMetadata]:
    """
    Retrieve all rosbags from the database.

    Returns:
        List of RosbagMetadata objects
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row  # This lets us access columns by name
        cursor = await db.execute("SELECT * FROM rosbags ORDER BY upload_time DESC")
        rows = await cursor.fetchall()

        # Convert database rows to RosbagMetadata objects
        return [RosbagMetadata(**dict(row)) for row in rows]


async def get_rosbag_by_filename(filename: str) -> Optional[RosbagMetadata]:
    """
    Retrieve a rosbag by its filename (for duplicate detection).

    Args:
        filename: The filename to search for

    Returns:
        RosbagMetadata object if found, None otherwise
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM rosbags WHERE filename = ?", (filename,))
        row = await cursor.fetchone()

        if row:
            return RosbagMetadata(**dict(row))
        return None


async def get_rosbag_by_id(rosbag_id: int) -> Optional[RosbagMetadata]:
    """
    Retrieve a specific rosbag by its ID.

    Args:
        rosbag_id: The ID of the rosbag to retrieve

    Returns:
        RosbagMetadata object if found, None otherwise
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM rosbags WHERE id = ?", (rosbag_id,))
        row = await cursor.fetchone()

        if row:
            return RosbagMetadata(**dict(row))
        return None


async def delete_rosbag(rosbag_id: int) -> bool:
    """
    Delete a rosbag from the database and its directory from disk.

    Args:
        rosbag_id: The ID of the rosbag to delete

    Returns:
        True if deletion was successful, False otherwise
    """
    import shutil

    # First, get the rosbag to find its directory path
    rosbag = await get_rosbag_by_id(rosbag_id)
    if not rosbag:
        return False

    # Delete the directory from disk (recursively)
    if os.path.exists(rosbag.directory_path):
        if os.path.isdir(rosbag.directory_path):
            shutil.rmtree(rosbag.directory_path)
        else:
            # Backwards compatibility: if it's a file (old schema), delete as file
            os.remove(rosbag.directory_path)

    # Delete from database
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM rosbags WHERE id = ?", (rosbag_id,))
        await db.commit()

    return True


async def update_rosbag_directory_path(rosbag_id: int, new_directory_path: str) -> bool:
    """
    Update the directory_path for a rosbag.

    Args:
        rosbag_id: ID of the rosbag to update
        new_directory_path: New directory path

    Returns:
        True if successful
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE rosbags SET directory_path = ? WHERE id = ?",
            (new_directory_path, rosbag_id)
        )
        await db.commit()

    return True


async def update_rosbag_state(
    rosbag_id: int,
    state: str,
    error_message: str = None
) -> bool:
    """
    Update the processing state of a rosbag.

    Args:
        rosbag_id: ID of the rosbag to update
        state: New state ("pending", "processing", "ready", "failed")
        error_message: Error details when state is "failed"

    Returns:
        True if successful, False if rosbag not found
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            """UPDATE rosbags
               SET state = ?, error_message = ?
               WHERE id = ?""",
            (state,  error_message, rosbag_id)
        )
        await db.commit()
        return cursor.rowcount > 0


async def update_rosbag_finished_status(rosbag_id: int, finished_status: bool) -> bool:
    """
    Update the finished_status of a rosbag.

    Args:
        rosbag_id: ID of the rosbag to update
        finished_status: True if rosbag processing completed successfully

    Returns:
        True if successful, False if rosbag not found
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "UPDATE rosbags SET finished_status = ? WHERE id = ?",
            (finished_status, rosbag_id)
        )
        await db.commit()
        return cursor.rowcount > 0


async def update_rosbag_failed(rosbag_id: int, failed: bool) -> bool:
    """
    Update the failed status of a rosbag.

    Args:
        rosbag_id: ID of the rosbag to update
        failed: True if rosbag processing failed

    Returns:
        True if successful, False if rosbag not found
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "UPDATE rosbags SET failed = ? WHERE id = ?",
            (failed, rosbag_id)
        )
        await db.commit()
        return cursor.rowcount > 0


async def get_rosbags_by_state(state: str) -> List[RosbagMetadata]:
    """
    Retrieve all rosbags with a specific state.

    Args:
        state: State to filter by ("pending", "processing", "ready", "failed")

    Returns:
        List of RosbagMetadata objects with the specified state
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM rosbags WHERE state = ? ORDER BY upload_time DESC",
            (state,)
        )
        rows = await cursor.fetchall()
        return [RosbagMetadata(**dict(row)) for row in rows]


async def get_pending_rosbags_grouped_by_commit() -> dict:
    """
    Group pending rosbags by their git commit hash.

    Returns:
        Dictionary mapping git_commit to list of RosbagMetadata objects
    """
    pending = await get_rosbags_by_state("pending")
    grouped = {}
    for rosbag in pending:
        commit = rosbag.git_commit
        if commit not in grouped:
            grouped[commit] = []
        grouped[commit].append(rosbag)
    return grouped


async def get_failed_rosbags() -> List[RosbagMetadata]:
    """
    Retrieve all rosbags with state 'failed'.

    Returns:
        List of RosbagMetadata objects with failed state
    """
    return await get_rosbags_by_state("failed")


async def get_rosbags_by_track_date(date_str: str) -> List[RosbagMetadata]:
    """
    Retrieve all rosbags recorded on a specific date.

    Args:
        date_str: Date prefix in YYYY-MM-DD format

    Returns:
        List of RosbagMetadata objects matching the date
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM rosbags WHERE rosbag_date LIKE ? ORDER BY upload_time DESC",
            (f"{date_str}%",)
        )
        rows = await cursor.fetchall()
        return [RosbagMetadata(**dict(row)) for row in rows]


# Valid mat file types for query validation
VALID_MAT_TYPES = ["odom", "velocity_control", "steering_control", "map"]

# Map mat type name to DB column name
MAT_TYPE_TO_COLUMN = {t: f"has_{t}_mat" for t in VALID_MAT_TYPES}


async def update_rosbag_mat_flags(rosbag_id: int, rosbag_dir: str) -> bool:
    """
    Check filesystem for .mat files and update DB flags accordingly.

    Args:
        rosbag_id: ID of the rosbag to update
        rosbag_dir: Path to the rosbag directory

    Returns:
        True if successful
    """
    flags = {
        "has_odom_mat": os.path.exists(os.path.join(rosbag_dir, "odom.mat")),
        "has_velocity_control_mat": os.path.exists(os.path.join(rosbag_dir, "velocity_control.mat")),
        "has_steering_control_mat": os.path.exists(os.path.join(rosbag_dir, "steering_control.mat")),
        "has_map_mat": os.path.exists(os.path.join(rosbag_dir, "map.mat")),
    }

    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            """UPDATE rosbags
               SET has_odom_mat = ?, has_velocity_control_mat = ?,
                   has_steering_control_mat = ?, has_map_mat = ?
               WHERE id = ?""",
            (
                flags["has_odom_mat"],
                flags["has_velocity_control_mat"],
                flags["has_steering_control_mat"],
                flags["has_map_mat"],
                rosbag_id,
            )
        )
        await db.commit()

    return True


async def update_rosbag_has_params(rosbag_id: int, has_params: bool) -> bool:
    """
    Update the has_params flag for a rosbag.

    Args:
        rosbag_id: ID of the rosbag to update
        has_params: True if rosbag has parameter files

    Returns:
        True if successful
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE rosbags SET has_params = ? WHERE id = ?",
            (has_params, rosbag_id)
        )
        await db.commit()

    return True


async def reset_rosbag_mat_flags(rosbag_id: int) -> bool:
    """
    Reset all mat file flags to False (used during reprocessing).

    Args:
        rosbag_id: ID of the rosbag to reset

    Returns:
        True if successful
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            """UPDATE rosbags
               SET has_odom_mat = FALSE, has_velocity_control_mat = FALSE,
                   has_steering_control_mat = FALSE, has_map_mat = FALSE
               WHERE id = ?""",
            (rosbag_id,)
        )
        await db.commit()

    return True


async def get_rosbags_with_mat(mat_types: List[str]) -> List[RosbagMetadata]:
    """
    Get rosbags where ALL specified mat flags are True (AND logic).

    Only considers rosbags in 'ready' state.

    Args:
        mat_types: List of mat type names (e.g., ["odom", "map"])

    Returns:
        List of RosbagMetadata objects matching the criteria
    """
    conditions = []
    for mat_type in mat_types:
        col = MAT_TYPE_TO_COLUMN.get(mat_type)
        if col:
            conditions.append(f"{col} = TRUE")

    if not conditions:
        return []

    where_clause = " AND ".join(conditions)

    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            f"SELECT * FROM rosbags WHERE state = 'ready' AND {where_clause} ORDER BY upload_time DESC"
        )
        rows = await cursor.fetchall()
        return [RosbagMetadata(**dict(row)) for row in rows]


async def get_rosbags_without_mat(mat_types: List[str]) -> List[RosbagMetadata]:
    """
    Get rosbags where ANY specified mat flag is False (OR logic).

    Only considers rosbags in 'ready' state.

    Args:
        mat_types: List of mat type names (e.g., ["odom", "map"])

    Returns:
        List of RosbagMetadata objects matching the criteria
    """
    conditions = []
    for mat_type in mat_types:
        col = MAT_TYPE_TO_COLUMN.get(mat_type)
        if col:
            conditions.append(f"{col} = FALSE")

    if not conditions:
        return []

    where_clause = " OR ".join(conditions)

    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            f"SELECT * FROM rosbags WHERE state = 'ready' AND ({where_clause}) ORDER BY upload_time DESC"
        )
        rows = await cursor.fetchall()
        return [RosbagMetadata(**dict(row)) for row in rows]


async def get_rosbag_by_directory_path(directory_path: str) -> Optional[RosbagMetadata]:
    """
    Retrieve a rosbag by its directory path.
    
    Args:
        directory_path: The directory path to search for
    
    Returns:
        RosbagMetadata object if found, None otherwise
    """
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM rosbags WHERE directory_path = ?", 
            (directory_path,)
        )
        row = await cursor.fetchone()
        
        if row:
            return RosbagMetadata(**dict(row))
        return None