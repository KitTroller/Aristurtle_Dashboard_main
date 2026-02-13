# ROS2 Rosbag Manager

A web application for managing ROS2 rosbags with automatic git commit tracking. Built for Formula Student Driverless teams to efficiently store, organize, and access rosbags captured at different git commits.

## Problem Statement

When working with ROS2 rosbags, you often need the exact ROS2 interface definitions (message types) that existed when the rosbag was captured. Previously, this required:
1. Finding when the rosbag was captured
2. Manually checking out to that git commit
3. Rebuilding the ROS2 workspace
4. Playing the rosbag

This was tedious, error-prone, and disrupted development workflow.

## Solution

This application provides:
- **Web-based interface** for uploading and managing rosbags
- **Automatic git commit tracking** when rosbags are uploaded
- **Centralized storage** accessible by the entire team
- **Easy search and filtering** of rosbags by commit, date, or description

## Architecture

### Technology Stack

**Backend:**
- Python 3.10+
- FastAPI (modern async web framework)
- SQLite (lightweight database)
- Uvicorn (ASGI server)

**Frontend:**
- React 18 (UI library)
- Vite (build tool)
- Modern JavaScript/ES6+

**Communication:**
- REST API over HTTP
- JSON data format

### Project Structure

```
serverRosbag/
├── backend/
│   ├── main.py           # FastAPI server & API endpoints
│   ├── models.py         # Data models (Pydantic)
│   ├── database.py       # Database operations (SQLite)
│   ├── requirements.txt  # Python dependencies
│   ├── rosbags/          # Storage directory for rosbag files
│   └── rosbags.db        # SQLite database (auto-created)
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx       # Main React component
│   │   ├── App.css       # Styling
│   │   └── main.jsx      # React entry point
│   ├── package.json      # JavaScript dependencies
│   └── index.html        # HTML template
│
└── README.md             # This file
```

## How It Works

### Backend (FastAPI Server)

The backend is a Python server that:

1. **Stores rosbag files** in the `backend/rosbags/` directory
2. **Tracks metadata** in a SQLite database:
   - Filename
   - Git commit hash (automatically detected)
   - Upload timestamp
   - File size
   - Optional description
3. **Provides API endpoints**:
   - `POST /api/upload` - Upload a rosbag
   - `GET /api/rosbags` - List all rosbags
   - `GET /api/rosbag/{id}` - Get specific rosbag info
   - `DELETE /api/rosbag/{id}` - Delete a rosbag
   - `GET /api/rosbag/{id}/download` - Download a rosbag

### Frontend (React Application)

The frontend is a single-page application that:

1. **Displays all rosbags** in a sortable table
2. **Provides upload interface** with drag-and-drop support
3. **Shows git commit** for each rosbag
4. **Allows download/delete** operations
5. **Auto-refreshes** after changes

### Data Flow

```
User Browser (React)
    |
    | HTTP Requests (JSON/FormData)
    ↓
Backend Server (FastAPI)
    |
    ├→ File System (stores .bag files)
    └→ SQLite Database (stores metadata)
```

## Setup & Installation

### Prerequisites

- Python 3.10 or higher
- Node.js 18 or higher
- Git

### Backend Setup

```bash
# Navigate to backend directory
cd backend/

# Install Python dependencies
pip install -r requirements.txt

# Start the backend server
python3 main.py
```

The backend will start on `http://localhost:8000`

### Frontend Setup

```bash
# Navigate to frontend directory
cd frontend/

# Install JavaScript dependencies
npm install

# Start the development server
npm run dev
```

The frontend will start on `http://localhost:5173/`

## Usage

### Accessing the Application

1. Open your web browser
2. Navigate to `http://localhost:5173/`
3. You should see the Rosbag Manager interface

### Uploading a Rosbag

1. Click "Choose File" in the Upload section
2. Select your rosbag file
3. (Optional) Add a description
4. Click "Upload"
5. The git commit is automatically detected and stored

### Viewing Rosbags

- All uploaded rosbags appear in the table below
- You can see:
  - ID
  - Filename
  - Git commit hash
  - Upload timestamp
  - File size
  - Description

### Downloading a Rosbag

- Click the download button (⬇) next to any rosbag
- The file will download to your browser's download folder

### Deleting a Rosbag

- Click the delete button (🗑) next to any rosbag
- Confirm the deletion
- Both the database record and file are removed

## API Documentation

The backend automatically generates interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

You can test all API endpoints directly from these interfaces.

## Key Concepts Explained

### FastAPI

FastAPI is a modern Python web framework that:
- Uses type hints for automatic validation
- Generates API documentation automatically
- Supports async/await for better performance
- Is very fast (comparable to Node.js)

### React

React is a JavaScript library for building user interfaces:
- Component-based (build UI from reusable pieces)
- Declarative (describe what you want, React handles updates)
- Fast (only updates what changed)

### REST API

REST is a way of designing web APIs:
- Uses HTTP methods (GET, POST, DELETE)
- Resources are accessed via URLs
- Stateless (each request is independent)
- Returns JSON data

### SQLite

SQLite is a lightweight database:
- Single file on disk (`rosbags.db`)
- No separate server needed
- Perfect for small to medium applications
- Can be upgraded to PostgreSQL later if needed

## Current Limitations & Future Enhancements

### What We Built Today (MVP)

- ✅ Web UI for uploading rosbags
- ✅ Automatic git commit tracking
- ✅ Centralized storage
- ✅ List/search/delete functionality
- ✅ Download rosbags

### What's Missing (Phase 2+)

1. **Docker Integration** (CRITICAL for your use case)
   - Automatically spin up containers with correct git commit
   - Play rosbags in isolated environments
   - No manual checkouts needed

2. **Live Visualization**
   - Integrate Foxglove or rviz2
   - Stream rosbag data to browser
   - Real-time playback controls

3. **Advanced Analysis**
   - Extract topic information from rosbags
   - Show message counts, frequencies
   - Plot data preview

4. **User Authentication**
   - Login system
   - User permissions
   - Track who uploaded what

5. **Search & Filtering**
   - Search by filename, commit, date
   - Filter by date range
   - Sort by various fields

6. **Rosbag Metadata Extraction**
   - Parse rosbag headers
   - Show topics, message types
   - Display duration, start/end time

## Docker Integration (Next Steps)

Here's how you would implement Docker integration:

### Concept

```
User clicks "Play Rosbag X"
    ↓
Backend checks git commit for Rosbag X
    ↓
Backend spins up Docker container:
  - Checks out that git commit
  - Builds ROS2 workspace
  - Plays the rosbag
    ↓
Rosbag plays in isolated environment
```

### Implementation Steps

1. **Create Dockerfile** for your ROS2 workspace
2. **Add Docker API integration** to backend
3. **Build container images** for different commits
4. **Add playback controls** to frontend
5. **Stream ROS2 data** to Foxglove/rviz2

### Example Dockerfile

```dockerfile
FROM ros:humble

# Copy your workspace
COPY . /workspace
WORKDIR /workspace

# Install dependencies
RUN rosdep install --from-paths src --ignore-src -y

# Build workspace
RUN . /opt/ros/humble/setup.bash && colcon build

# Entry point
CMD ["/bin/bash"]
```

## Troubleshooting

### Backend won't start

**Error: `ModuleNotFoundError: No module named 'fastapi'`**
- Solution: Install dependencies with `pip install -r requirements.txt`

**Error: `Address already in use`**
- Solution: Another process is using port 8000. Kill it or change the port in `main.py`

### Frontend won't start

**Error: `Cannot find module`**
- Solution: Run `npm install` in the frontend directory

**Error: `Port 5173 is already in use`**
- Solution: Kill the process using that port or change it in `vite.config.js`

### CORS Errors

**Error: `Access-Control-Allow-Origin`**
- Solution: Make sure the backend is running on `http://localhost:8000`
- Check that CORS middleware is enabled in `main.py` (it is by default)

### Upload Fails

**Error: `git-not-installed`**
- Solution: Git is not installed. The app will store "git-not-installed" as the commit
- To fix: Install git

**Error: `unknown` commit**
- Solution: You're not in a git repository
- To fix: Initialize git with `git init` in your workspace

## Learning Resources

### Python/FastAPI
- FastAPI Official Docs: https://fastapi.tiangolo.com/
- Python Async/Await Tutorial: https://realpython.com/async-io-python/

### React
- React Official Docs: https://react.dev/
- React Tutorial: https://react.dev/learn

### Web Development
- MDN Web Docs: https://developer.mozilla.org/
- HTTP Methods: https://developer.mozilla.org/en-US/docs/Web/HTTP/Methods

### Docker (for Phase 2)
- Docker Official Tutorial: https://docs.docker.com/get-started/
- Docker Python SDK: https://docker-py.readthedocs.io/

## Contributing

This is your team's internal tool. To extend it:

1. **Add new API endpoints** in `backend/main.py`
2. **Add new database operations** in `backend/database.py`
3. **Add new UI components** in `frontend/src/`
4. **Update this README** with new features

## License

Internal tool for Formula Student Driverless. Not for public distribution.

---

**Built with ❤️ for Formula Student Driverless**
**Version 1.0 - MVP (Minimum Viable Product)**
