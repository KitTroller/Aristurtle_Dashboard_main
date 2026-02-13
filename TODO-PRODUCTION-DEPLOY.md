# TODO: Production Deployment & Multi-App Portal

## TL;DR

Build an ARISTURTLE engineering portal with: (1) a gateway service handling IMAP authentication + optional Google OAuth binding, (2) a login page + app router page + settings page as plain HTML, (3) nginx reverse proxy with path-based routing to completely isolated full-stack apps, (4) Docker-compose deployment. The existing Rosbag Manager becomes the first app mounted at `/rosbags/`.

---

## Requirements (User-Supplied, Verbatim)

1. **Login page**: "A login page for my members to login with their @aristurtle.gr mail (e.g. tsaousis@aristurtle.gr and the password for that email)"
   - HTML mockup provided (dark theme, Space Grotesk, precision_manufacturing icon)
   - IMAP primary auth + optional Google OAuth binding after first login
   - "Sign in with Google" button visible always; shows "not linked" message if unbound

2. **Router page**: "A router page that will have 3 options for 3 distinct full stack applications: Rosbag Manager, Telemetry, and LV Stock"
   - "Each app is running a frontend on its own port and its backend on its own port. They're completely different and disconnected. I want the routing page to just act as a router between these completely isolated full stack applications."
   - HTML mockup provided (3 cards with images, descriptions)

3. **Production readiness** from PRODUCTION-REVIEW.md (Tier 1 + Tier 2)

---

## Confirmed Decisions

| # | Decision | Choice |
|---|----------|--------|
| 1 | Auth mechanism | IMAP primary (mail.aristurtle.gr:993 SSL/TLS) + optional Google OAuth binding |
| 2 | Session management | JWT in HTTP-only cookie (HS256, shared secret across services) |
| 3 | Multi-app architecture | Completely isolated apps; gateway as separate router service |
| 4 | Docker strategy | docker-compose with ros:humble base for rosbag backend |
| 5 | Branding | ARISTURTLE branding everywhere |
| 6 | SSO button | Show both email/password + Google button; handle "not linked" case |
| 7 | Upload limit | Configurable via env var `MAX_UPLOAD_SIZE_GB`, default 10 GB |
| 8 | Google binding UX | Settings page (gear icon on router page header) |
| 9 | URL structure | Path-based: `/rosbags/`, `/telemetry/`, `/stock/` |
| 10 | Gateway location | In this repo: `gateway/` directory |
| 11 | Gateway tech | Plain HTML + vanilla JS (no React, no build step) |
| 12 | IMAP server | `mail.aristurtle.gr:993` SSL/TLS, self-hosted Plesk on GrServer, Let's Encrypt cert |
| 13 | SSL certificates | Independent Let's Encrypt via certbot on Beast server (auto-renews, no dependency on Plesk). HTTP-only by default until domain DNS is pointed. Certbot container in docker-compose as optional step. |
| 14 | SSH keys for GitLab | Volume-mount existing server GitLab account SSH key into rosbag-api container (`~/.ssh:/root/.ssh:ro`) |
| 15 | Docker data persistence | Bind mounts — map host directories into containers (rosbags, databases, build_cache). Data stays visible on host for inspection/backup. |
| 16 | Domain | Default `localhost` via `DOMAIN` env var. Production: set `DOMAIN=tools.aristurtle.gr` (or chosen domain) in `.env`. |

---

## Architecture

### System Diagram

```
nginx (port 443/80, single entry point)
│
├── /login              → gateway/static/login.html     (public)
├── /settings           → gateway/static/settings.html  (protected)
├── /                   → gateway/static/router.html    (protected)
├── /api/auth/*         → gateway-api:8001              (auth backend)
│
├── /rosbags/           → rosbag frontend (built static) (protected)
├── /rosbags/api/*      → rosbag-api:8000               (protected)
│
├── /telemetry/         → (future app)                   (protected)
├── /telemetry/api/*    → (future app)                   (protected)
│
├── /stock/             → (future app)                   (protected)
└── /stock/api/*        → (future app)                   (protected)
```

### Auth Flow

```
1. User hits any protected URL
2. nginx checks JWT cookie (via auth_request to gateway-api /verify)
3. No valid JWT → redirect to /login
4. User enters email + password → POST /api/auth/login
5. Gateway validates via IMAP (mail.aristurtle.gr:993)
6. Success → gateway creates JWT, sets HTTP-only cookie on domain
7. Redirect to / (router page)
8. User clicks app card → navigated to /rosbags/ (or /telemetry/, /stock/)
9. App backend validates JWT using shared secret (defense in depth)
```

### Google OAuth Binding Flow

```
1. User already logged in (via IMAP), on settings page
2. Clicks "Link Google Account"
3. Redirect to Google OAuth consent screen
4. Google redirects back to /api/auth/google/callback
5. Gateway stores mapping: aristurtle_email ↔ google_email in users DB
6. Next login: user can click "Sign in with Google" on login page
7. Google OAuth flow → gateway looks up linked aristurtle email → issues JWT
```

### Directory Structure

```
serverRosbag/
├── gateway/                        # NEW: Auth gateway service
│   ├── static/                     # HTML pages (served directly by nginx)
│   │   ├── login.html              # Login page (IMAP + Google OAuth)
│   │   ├── router.html             # App selection hub (3 cards)
│   │   ├── settings.html           # Profile + Google account binding
│   │   ├── css/
│   │   │   └── shared.css          # Shared styles (grid pattern, fonts, colors)
│   │   ├── js/
│   │   │   ├── auth.js             # Shared auth utilities (cookie check, redirects)
│   │   │   ├── login.js            # Login form logic (IMAP submit, Google redirect)
│   │   │   ├── router.js           # Router page logic (user info, logout)
│   │   │   └── settings.js         # Google binding logic
│   │   └── assets/
│   │       └── logo.png            # ARISTURTLE logo
│   ├── api/                        # Auth API (FastAPI)
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI app, CORS, routes
│   │   ├── config.py               # Env var configuration
│   │   ├── auth_imap.py            # IMAP login verification
│   │   ├── auth_google.py          # Google OAuth flow (optional)
│   │   ├── jwt_utils.py            # JWT create / validate / shared secret
│   │   ├── database.py             # Users SQLite DB (email, google_email, created_at)
│   │   └── models.py               # Pydantic models (LoginRequest, UserResponse, etc.)
│   ├── requirements.txt            # FastAPI, PyJWT, aiofiles
│   └── Dockerfile                  # Lightweight Python image
│
├── frontend/                       # EXISTING: Rosbag Manager React app
│   ├── src/                        # (unchanged structure, modified files noted below)
│   ├── .env.example                # NEW: VITE_API_BASE_URL=/rosbags/api
│   └── Dockerfile                  # NEW: multi-stage build (node → static dist)
│
├── backend/                        # EXISTING: Rosbag Manager FastAPI
│   ├── src/
│   │   ├── main.py                 # MODIFIED: add JWT middleware, upload limits, CORS
│   │   ├── config.py               # MODIFIED: add env-based configuration
│   │   ├── jwt_middleware.py        # NEW: JWT cookie validation middleware
│   │   └── ...                     # (rest unchanged)
│   ├── .env.example                # NEW: JWT_SECRET, MAX_UPLOAD_SIZE_GB, etc.
│   └── Dockerfile                  # NEW: ros:humble base image
│
├── nginx/                          # NEW: Reverse proxy config
│   ├── nginx.conf                  # Path-based routing, SSL, auth_request
│   └── Dockerfile                  # NEW: multi-stage (build frontend + nginx)
│
├── docker-compose.yml              # NEW: orchestrates all services
├── .env.example                    # NEW: root env template (JWT_SECRET, IMAP, etc.)
├── backup/                         # NEW: backup scripts
│   └── backup_databases.sh         # Cron-ready SQLite backup script
└── ...
```

### Services in docker-compose

| Service | Base Image | Internal Port | Purpose |
|---------|-----------|---------------|---------|
| `nginx` | nginx:alpine + built frontend | 443, 80 (exposed) | Reverse proxy, static files, SSL termination |
| `gateway-api` | python:3.11-slim | 8001 | Auth API (IMAP, Google OAuth, JWT) |
| `rosbag-api` | ros:humble | 8000 | Rosbag Manager backend |

Frontend is built at image build time and baked into the nginx image (no running service needed).

---

## Facts (Current Codebase — Unchanged from Analysis)

### Hardcoded API URLs (must fix)
- `frontend/src/App.jsx:10` → `const API_URL = 'http://localhost:8000'`
- `frontend/src/components/DataAnalysisPanel.jsx:27` → `const API_URL = 'http://localhost:8000'`

### CORS wide open (must fix)
- `backend/src/main.py:36` → `allow_origins=["*"]`

### No upload limits (must fix)
- `backend/src/main.py:80-122` → accepts unlimited file uploads

### Unused backup config (must implement)
- `backend/src/config.py:29-30` → `BACKUP_DB_PATH` and `BACKUP_JSON_PATH` defined, never used

### No error boundaries (must fix)
- Any chart component crash takes down entire UI

### Print-based logging (should fix)
- `backend/src/processor/processor.py` and others use `print()` with emoji prefixes

### Vite base path (must change)
- `frontend/vite.config.js` → no `base` configured (defaults to `/`)
- Must set `base: '/rosbags/'` for path-based routing

### react-router-dom installed but unused
- `frontend/package.json:17` → `"react-router-dom": "^7.11.0"`
- Not imported or used anywhere — **can be removed** since routing is now handled by nginx + gateway HTML pages (each app is standalone)

---

## Additional Requirements (Added During Planning)

1. **"Keep me signed in" checkbox** on login page:
   - Unchecked: session cookie (deleted on browser close) + short JWT expiry (12 hours)
   - Checked: persistent cookie with `Max-Age` + long JWT expiry (30 days)
   - Login request sends `remember_me: true/false` to backend
2. **Docker must incorporate `setup_server.sh` requirements**: The existing setup script installs ROS2 Humble, MCAP tools (`helper_files/install_mcap.sh`), analyzeRB (`helper_files/analyzeRosBag/install_analyzeRB.sh`), SSH keys for GitLab, builds ros2_ws. The Dockerfile for rosbag-api must replicate all of these.
3. **Task-by-task implementation**: Implement one milestone at a time, show progress, wait for user confirmation before continuing.

---

## Implied Decisions

- "Forgot password" link on login page → will say "Contact your team admin" (IMAP passwords are managed in Plesk)
- Telemetry and LV Stock cards on router page → clickable but show disabled/"Coming Soon" state since those apps don't exist yet
- Gateway users DB is separate from rosbags.db — stored in `gateway/data/users.db`
- Google OAuth is optional — if `GOOGLE_CLIENT_ID` env var is not set, "Sign in with Google" button is hidden
- JWT expiry: 12 hours (no "keep me signed in") or 30 days (with "keep me signed in")
- `react-router-dom` can be removed from Rosbag Manager's package.json (routing is nginx-level, not client-side)

---

## Plan (Milestones)

### Milestone 1: Gateway Service — Auth Backend ✅ COMPLETED
**Goal**: Working IMAP authentication with JWT cookies

1. ✅ Create `gateway/api/` FastAPI app structure
2. ✅ Implement `config.py` (env vars: IMAP_HOST, IMAP_PORT, JWT_SECRET, JWT_EXPIRY_DAYS)
3. ✅ Implement `auth_imap.py` (async IMAP login to mail.aristurtle.gr:993 SSL)
4. ✅ Implement `jwt_utils.py` (create JWT, validate JWT, extract user)
5. ✅ Implement `database.py` (users table: email, google_email, created_at, last_login)
6. ✅ Implement `models.py` (LoginRequest, LoginResponse, UserResponse)
7. ✅ Implement `main.py` with endpoints:
   - `POST /login` — IMAP auth → create user record if first login → set JWT cookie
   - `POST /logout` — clear JWT cookie
   - `GET /me` — return current user from JWT
   - `GET /verify` — 200 if valid JWT, 401 if not (for nginx auth_request)
   - `GET /google/enabled` — check if Google OAuth is configured
8. ✅ Write `requirements.txt`

### Milestone 2: Gateway Frontend — HTML Pages ✅ COMPLETED
**Goal**: Login, router, and settings pages matching mockups with ARISTURTLE branding

9. ✅ Create `gateway/static/css/shared.css` (shared styles: grid pattern, fonts, spinner, toast)
10. ✅ Create `gateway/static/login.html` (ARISTURTLE branding, email/password, "Keep me signed in", Google button)
11. ✅ Create `gateway/static/js/login.js` (form submit, error handling, Google redirect, already-authed check)
12. ✅ Create `gateway/static/router.html` (3 cards: Rosbags active, Telemetry/LV Stock "Coming Soon")
13. ✅ Create `gateway/static/js/router.js` (auth check, user info, logout)
14. ✅ Create `gateway/static/js/auth.js` (shared: checkAuth, fetchUser, logout, isGoogleOAuthEnabled, showToast, getInitials)
15. ✅ Create `gateway/static/settings.html` (profile info, Google linking/unlinking, session logout)
16. ✅ Create `gateway/static/js/settings.js` (Google binding flow, unlink confirmation, date formatting)

### Milestone 3: Rosbag Manager Integration ✅ COMPLETED
**Goal**: Existing app works at `/rosbags/` path with JWT protection

17. ✅ Replace hardcoded API URLs in `App.jsx`, `DataAnalysisPanel.jsx`, and `FoxglovePlayer.jsx` with env var `VITE_API_BASE_URL`
18. ✅ Update `vite.config.js`: set `base: '/rosbags/'` + fix logo path to use `import.meta.env.BASE_URL`
19. ✅ Create `frontend/.env.example` with `VITE_API_BASE_URL`
20. ✅ Add `backend/src/jwt_middleware.py` — validate JWT cookie on all routes (bypassed when JWT_SECRET empty)
21. ✅ Add upload size limit enforcement in `backend/src/main.py` (`MAX_UPLOAD_SIZE_GB` env var, default 10GB)
22. ✅ Tighten CORS in `backend/src/main.py` (configurable via env var `ALLOWED_ORIGINS`)
23. ✅ Add `backend/.env.example`
24. ✅ Create `frontend/src/components/ErrorBoundary.jsx` — wrap chart components inside ChartCard
25. ✅ Remove `react-router-dom` from `package.json` (unused, lockfile updated)

### Milestone 4: nginx + Docker + Deployment ✅ COMPLETED
**Goal**: `docker-compose up` runs everything

26. ✅ Create `nginx/nginx.conf` — auth_request to gateway /verify, path-based routing, public /login + /css/ + /js/ + /assets/ + /api/auth/*, protected / + /settings + /rosbags/ + /rosbags/api/*, client_max_body_size 10G, HTTPS block commented out
27. ✅ Create `nginx/Dockerfile` — multi-stage: Node 20 builds frontend (VITE_API_BASE_URL=/rosbags/api), nginx:alpine serves dist + gateway static
28. ✅ Create `gateway/Dockerfile` — python:3.11-slim, uvicorn on 8001, gateway/data/ bind-mounted for users.db
29. ✅ Create `backend/Dockerfile` — ros:humble, colcon, MCAP binary, analyzeRB script, uvicorn on 8000. ros2_ws/ bind-mounted (needs git history). SSH keys mounted at runtime.
30. ✅ Create `docker-compose.yml` — 3 services + optional certbot. Bind mounts: data/, backend/rosbags/, backend/build_cache/, gateway/data/, ros2_ws/, ~/.ssh. DATABASE_PATH env override for Docker.
31. ✅ Create root `.env.example` — JWT_SECRET (required), DOMAIN, IMAP, upload limit, CORS, Google OAuth
32. ✅ Create `backup/backup_databases.sh` — SQLite .backup for both DBs, 30-day retention, cron-ready

### Milestone 5: Production Hardening
**Goal**: Logging, error handling, resilience

33. Replace `print()` with Python `logging` module in rosbag backend (file rotation)
34. Add structured logging to gateway backend
35. Enable SQLite WAL mode on both databases
36. Test and verify error boundaries isolate chart crashes

### Milestone 6: Google OAuth (Optional — Enable When Ready)
**Goal**: Members can bind Google account for one-click login

37. Implement `gateway/api/auth_google.py` (OAuth flow, callback, account binding)
38. Add Google OAuth endpoints to gateway:
    - `GET /google/login` — redirect to Google consent screen
    - `GET /google/callback` — handle OAuth callback, link or authenticate
    - `POST /google/unlink` — remove Google binding
39. Wire settings.html "Link Google Account" button
40. Wire login.html "Sign in with Google" button
41. Document Google Cloud project setup (OAuth consent screen, credentials)

---

## Environment Variables

| Variable | Service | Default | Description |
|----------|---------|---------|-------------|
| `JWT_SECRET` | all | (required) | Shared secret for HS256 JWT signing |
| `JWT_EXPIRY_DAYS` | gateway | `7` | JWT token lifetime |
| `IMAP_HOST` | gateway | `mail.aristurtle.gr` | IMAP server hostname |
| `IMAP_PORT` | gateway | `993` | IMAP server port |
| `GOOGLE_CLIENT_ID` | gateway | (empty = disabled) | Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | gateway | (empty = disabled) | Google OAuth client secret |
| `MAX_UPLOAD_SIZE_GB` | rosbag-api | `10` | Maximum upload size in GB |
| `ALLOWED_ORIGINS` | rosbag-api | `*` | CORS allowed origins (comma-separated) |
| `DOMAIN` | nginx | `localhost` | Server domain for cookies and CORS |

---

## Testing Requirements

| Area | Test |
|------|------|
| IMAP Auth | Valid login, invalid password, non-@aristurtle.gr email rejection, IMAP server unreachable handling |
| JWT | Cookie set on login, cleared on logout, expires correctly, invalid tokens return 401 |
| Protected routes | Unauthenticated requests to /rosbags/ redirect to /login, /api/* returns 401 |
| nginx routing | /login serves login.html, / serves router.html, /rosbags/ proxies to frontend, /rosbags/api/* proxies to backend |
| Upload limits | Files > 10GB rejected with clear error, smaller files accepted |
| Error boundaries | Chart crash isolated to single card, rest of UI functional |
| Google OAuth | Binding flow works, "Sign in with Google" works for bound users, "not linked" message for unbound |
| Docker | `docker-compose up` from clean state starts all services, `docker-compose down` clean shutdown |
| Backup | `backup_databases.sh` creates valid .bak copies, cron scheduling works |

---

## Documentation Updates

- `README.md` — Complete rewrite: project overview, architecture diagram, deployment with docker-compose, env var docs, development setup
- `.env.example` — All environment variables documented with comments
- `setup_server.sh` — Deprecate with note pointing to docker-compose
- `PRODUCTION-REVIEW.md` — Mark items as completed

---

## Risks & Considerations

1. **IMAP latency**: Each login makes a network call to mail.aristurtle.gr. If the mail server is slow, login feels slow. Mitigation: JWT caching means this only happens at login, not on every request.
2. **ROS2 Docker image size**: ~3-4GB. First build is slow. Subsequent builds use Docker cache. Server needs adequate disk.
3. **Vite base path change**: Setting `base: '/rosbags/'` affects all asset paths. Needs thorough testing to ensure nothing breaks (images, fonts, etc.).
4. **Cookie domain**: For path-based routing on the same domain, cookies work automatically. If the domain changes later, cookie config needs updating.
5. **Google OAuth setup**: Requires a Google Cloud project with OAuth consent screen. This is a manual step for the team admin. Can be deferred — the system works without it (Google button hidden when env vars not set).
