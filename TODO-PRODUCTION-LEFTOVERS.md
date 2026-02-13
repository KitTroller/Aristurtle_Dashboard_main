# TODO: Production Leftovers

## TL;DR

Milestones 1-4 are complete and tested locally via Docker Compose. The app works end-to-end: login, routing, rosbag upload, processing, and analysis. This file tracks what remains before deploying to a real server.

---

## Must-Have (Blocks Real Deployment)

### 1. HTTPS / SSL via Certbot

**Status**: HTTP only — JWT cookies sent in plaintext
**Risk**: Critical security issue — tokens can be intercepted on the network

**What's needed**:
- Point DNS A record for the production domain to the server
- Uncomment certbot service in `docker-compose.yml`
- Run: `docker compose run --rm certbot certonly --webroot -w /var/www/certbot -d <domain>`
- Uncomment HTTPS server block in `nginx/nginx.conf` (lines 132-157)
- Add HTTP→HTTPS redirect
- Set `Secure` flag on JWT cookies (gateway `jwt_utils.py`)

**Blocked by**: Knowing the production domain and having DNS access.

**Files affected**:
- `docker-compose.yml` — uncomment certbot service, add cert volumes to nginx
- `nginx/nginx.conf` — uncomment HTTPS block, add redirect
- `gateway/api/jwt_utils.py` — add `secure=True` to cookie

### 2. Domain Configuration in nginx

**Status**: `nginx.conf:37` hardcodes `server_name localhost`
**Risk**: nginx won't respond correctly on the real domain

**What's needed**:
- Replace `server_name localhost` with actual domain
- Options: (A) build-time ARG, (B) `envsubst` template at container start, (C) manual edit
- Cookie domain in gateway should also be set to the production domain

**Files affected**:
- `nginx/nginx.conf` — `server_name`
- `gateway/api/config.py` — `DOMAIN` env var (already exists, just needs `.env` update)
- `.env` — set `DOMAIN=tools.aristurtle.gr` (or chosen domain)

### 3. CORS Lockdown

**Status**: `ALLOWED_ORIGINS=*` in `.env.example`
**Risk**: Any website can make authenticated API requests using the user's cookies

**What's needed**:
- Set `ALLOWED_ORIGINS=https://<domain>` in production `.env`
- Already supported — just needs the correct value at deploy time

**Files affected**:
- `.env` — set `ALLOWED_ORIGINS=https://tools.aristurtle.gr`

### 4. Missing favicon.ico

**Status**: nginx logs `open() "/etc/nginx/html/favicon.ico" failed (2: No such file or directory)`
**Risk**: Minor — broken favicon in browser tab, noisy logs

**What's needed**:
- Add favicon to `gateway/static/assets/favicon.ico`
- Add nginx location block to serve it (or use the ARISTURTLE logo)

**Files affected**:
- `gateway/static/assets/` — add favicon file
- `nginx/nginx.conf` — add `location = /favicon.ico` block

---

## Should-Have (Milestone 5: Production Hardening)

### 5. Replace print() with Python logging

**Status**: All backend output uses `print()` with emoji prefixes
**Risk**: No log rotation, no severity levels, hard to filter/search in production

**What's needed**:
- Replace `print()` calls with `logging.info()`, `logging.error()`, etc.
- Configure file rotation handler (e.g., 10MB files, keep 5)
- Add structured logging to gateway backend

**Files affected**:
- `backend/src/processor/processor.py`
- `backend/src/processor/processor_operations.py`
- `backend/src/upload_operations/upload.py`
- `backend/src/upload_operations/git_manager.py`
- `backend/src/upload_operations/build_cache.py`
- `gateway/api/main.py`

### 6. Enable SQLite WAL Mode

**Status**: Default journal mode (DELETE)
**Risk**: "database is locked" errors under concurrent read/write (e.g., upload while polling)

**What's needed**:
- Add `PRAGMA journal_mode=WAL;` on database init for both databases
- One-line change per database init function

**Files affected**:
- `backend/src/database/database.py` — `init_database()`
- `gateway/api/database.py` — `init_database()`

### 7. Cache-Control Headers on HTML Pages

**Status**: No cache headers — browser aggressively caches responses
**Risk**: Users see stale pages after deployments (we hit this exact issue during testing)

**What's needed**:
- Add `Cache-Control: no-cache` to HTML page locations (`/login`, `/`, `/settings`)
- Keep long cache on hashed assets (`/rosbags/assets/index-*.js`)

**Files affected**:
- `nginx/nginx.conf` — add `add_header Cache-Control "no-cache"` to HTML locations

---

## Nice-to-Have (Deferred)

### 8. Google OAuth (Milestone 6)

**Status**: Backend stubs exist, button auto-hides when `GOOGLE_CLIENT_ID` not set
**Risk**: None — works fine without it, just less convenient login

**What's needed**:
- Implement `gateway/api/auth_google.py` (OAuth flow, callback, account binding)
- Wire settings.html and login.html buttons
- Set up Google Cloud project with OAuth consent screen

### 9. Rate Limiting on Login

**Status**: No protection against brute-force login attempts
**Risk**: Attacker can try unlimited passwords via `/api/auth/login`

**What's needed**:
- Add rate limiting middleware (e.g., `slowapi` for FastAPI)
- Suggested: 5 attempts per minute per IP

**Files affected**:
- `gateway/api/main.py`
- `gateway/requirements.txt` — add `slowapi`

### 10. Health Check Endpoints

**Status**: No `/health` endpoint on either backend
**Risk**: No way to monitor uptime or configure Docker health checks

**What's needed**:
- Add `GET /health` to both backends (return 200 + service name + uptime)
- Add `healthcheck` directives to `docker-compose.yml`

**Files affected**:
- `backend/src/main.py`
- `gateway/api/main.py`
- `docker-compose.yml`

### 11. Deployment Documentation (README.md)

**Status**: No deployment guide
**Risk**: Only the developer can deploy — bus factor of 1

**What's needed**:
- Project overview and architecture diagram
- Step-by-step deployment with Docker Compose
- Environment variable reference
- Backup/restore procedures
- Troubleshooting guide

---

## Bugs Found During Testing (Fixed)

For reference, these were found and fixed during the Milestone 1-4 testing session:

| Bug | Root Cause | Fix |
|-----|-----------|-----|
| Login page downloaded instead of rendered | `default_type application/octet-stream` on extensionless URIs | Added `default_type text/html` to HTML location blocks |
| 500 error on router page after login | `alias` + `location = /` triggered nginx index module → `router.htmlindex.html` | Changed to `root` + `try_files /router.html =404` |
| `/rosbags/api/api/rosbags` — doubled path | `VITE_API_BASE_URL=/rosbags/api` + frontend appends `/api/...` | Changed build arg to `VITE_API_BASE_URL=/rosbags` |
| Git commit "unknown" in Docker | Submodule `.git` relative path pointed outside container | Mounted `.git/modules` at `/.git/modules` |
| "dubious ownership" git error | Host user vs container root ownership mismatch | `git config --global --add safe.directory` in Dockerfile |
| `rtcm_msgs` not found during build | `ros:humble` base missing sbg_driver dependencies | Added `ros-humble-rtcm-msgs`, `nmea-msgs`, `tf2-geometry-msgs` |
| CMakeCache path mismatch | Host-built `ros2_ws/build/` had baked-in host paths | Cleared with `sudo rm -rf ros2_ws/build/ install/ log/` |
| `cd: /app/ros2_ws: No such file or directory` | `reprocess_cli.py` symlink shifted `__file__` → wrong `PROJECT_DIR` | Added `ROS2_WORKSPACE_PATH=/ros2_ws` env var in docker-compose |
| `Device or resource busy` on clear DB | `shutil.rmtree` on Docker bind mount point | Clear contents only via `clear_directory()` helper |
| DB delete crashes running server | `os.remove(DATABASE_PATH)` while server uses it | `DELETE FROM rosbags` + `VACUUM` instead of file deletion |
