# Taskly

**CPSC 449 — Web Back-End Engineering | Semester Project**

Taskly is a web-based task manager that helps users organize personal tasks, track deadlines, and monitor progress. This project focuses on core backend functionality: a secure REST + WebSocket API, a PostgreSQL database, role-based access control, and three third-party API integrations.

## Project Overview

Students and other busy users often struggle to keep track of tasks and due dates. Our application provides a straightforward dashboard where users can create, update, complete, and delete their tasks in one place.

**Live app:** https://usetaskly.up.railway.app  
**Live API:** https://tasklyapi.up.railway.app (Swagger docs at https://tasklyapi.up.railway.app/docs)  
**Category:** Productivity / Task Management  
**Status:** Final: deployed on Railway with all core features  
**Student 1:** Kamilo Ramirez  
**Student 2:** Dillon Noronha

## Major Features

- **Accounts:** sign up, log in, and stay logged in with a JWT.
- **Task CRUD:** create, view, edit, change status, and delete your own tasks, with optional due dates.
- **Live updates:** changes made in one browser window show up in every other open window for the same user, without refreshing (WebSocket).
- **Dashboard stats:** totals by status, completion %, and overdue count (`GET /analytics`).
- **Admin role:** admins get an Admin page listing every user. Regular users can't reach it (403).
- **Holiday warnings:** a task due on or near a US public holiday shows a warning (Nager.Date).
- **Email reminders:** send yourself a reminder email for a task (Resend).
- **Google Calendar:** connect your Google account and add a task's due date to your calendar (OAuth 2.0).

## Backend Architecture

The backend is a FastAPI app in `backend/app/`. Each file has one job:

| Layer | Files | Responsibility |
| --- | --- | --- |
| App entry | `main.py` | Creates the app, CORS middleware, task CRUD routes, registers every router |
| Routers | `auth.py`, `register.py`, `admin.py`, `analytics.py`, `holidays.py`, `reminders.py`, `google_calendar.py`, `task_events.py` | One router per feature area |
| Auth / middleware | `auth.py` (`CurrentUser`, `AdminUser` dependencies), `security.py` | Token checks and role guards run before each protected route |
| Services | `security.py` (password hashing, JWT), `holidays.py` (Nager.Date + cache), `reminders.py` (Resend), `google_calendar.py` (Google OAuth + Calendar) | Business logic and outside API calls |
| Models | `models.py` | SQLAlchemy tables: `users`, `tasks`, `google_tokens` |
| Schemas | `schemas.py`, `holiday_schemas.py` | Pydantic request/response validation |
| Database | `database.py`, `migrations/` | Connection/session setup and Alembic migrations |

The React frontend in `frontend/` only talks to this API. All secrets stay on the backend.

## Database and Data Model

PostgreSQL, accessed through SQLAlchemy 2 and versioned with Alembic migrations (`0001` → `0002` → `0003` → `0004`).

| Table | Key columns | Notes |
| --- | --- | --- |
| `users` | `id`, `name`, `email` (unique), `password_hash`, `role` (`user` or `admin`), `created_at` | Passwords are stored only as scrypt hashes |
| `tasks` | `id`, `title`, `description`, `status` (`todo`, `in_progress`, `completed`), `due_date`, `created_at`, `google_event_id`, `user_id` → `users.id` | Every query filters by the signed-in owner |
| `google_tokens` | `user_id` → `users.id` (primary key), `access_token`, `refresh_token`, `expires_at` | One row per user who connected Google Calendar. Deleted with the user |

Relationships: one user has many tasks, and one user has at most one Google token row.

## Authentication and Authorization (RBAC)

- **Login:** `POST /auth/login` checks the password against its scrypt hash and returns an HS256 JWT that expires after 1 hour. The signing key is `JWT_SECRET` (an env var, never committed).
- **Protected routes:** the `CurrentUser` dependency reads `Authorization: Bearer <token>`, verifies the signature and expiry, and loads the user from the database. A missing or bad token gets 401.
- **Roles:** every user has a `role` of `user` or `admin`. Sign-up always creates `user`. Admins are created only by the provisioning script.
- **Role guard:** the `AdminUser` dependency re-checks the role from the database on every request. `GET /admin/users` uses it, so a regular user gets **403** even if they call the URL directly.
- **Ownership:** task routes only ever read or change the signed-in user's own tasks. Anyone else's task returns 404, even for admins.
- **WebSocket:** the client sends its token as the first message (never in the URL), and only gets notified about its own tasks.
- **Frontend:** `ProtectedRoute` and `AdminRoute` hide pages in the browser, but the backend checks above are the real security.

## API Endpoint Summary

Interactive docs: https://tasklyapi.up.railway.app/docs (Swagger).

| Method | Route | Access and success response |
| --- | --- | --- |
| GET | `/` | Public, 200 with application status |
| GET | `/health/db` | Public, 200 when PostgreSQL responds, 503 otherwise |
| POST | `/auth/register` | Public, 201 with the new user (role is always `user`); 409 if the email is taken; 422 for a bad email or a password under 8 characters |
| POST | `/auth/login` | Public, 200 with an expiring JWT bearer token |
| GET | `/auth/me` | Signed in, 200 with `id`, `name`, `email`, and `role` |
| POST | `/tasks` | Signed-in owner, 201 with the created task |
| GET | `/tasks` | Signed-in owner, 200 with owned tasks ordered by ID |
| GET | `/tasks/{task_id}` | Signed-in owner, 200 with the requested task |
| PUT | `/tasks/{task_id}` | Signed-in owner, 200 with the updated task |
| DELETE | `/tasks/{task_id}` | Signed-in owner, 204 with an empty body |
| GET | `/analytics` | Signed in, 200 with `total_tasks`, `todo`, `in_progress`, `completed`, `overdue`, `completion_rate` for your own tasks |
| GET | `/admin/users` | Admin only: 401 without a token, 403 for a regular user, 200 with every user's `id`, `name`, `email`, `role` |
| GET | `/holidays/{year}` | Public, 200 with that year's public holidays from Nager.Date (`?country=US` optional) |
| GET | `/holidays/check?date=YYYY-MM-DD` | Public, 200 saying whether the date is on or within 3 days of a holiday |
| POST | `/tasks/{task_id}/reminder` | Signed-in owner, 200 with `task_id` and Resend `message_id`; 422 if the task has no due date; 503 if `RESEND_API_KEY` is not set; 502 if Resend fails |
| GET | `/auth/google/status` | Signed in, 200 with `configured` (server has Google keys) and `connected` (you linked your calendar) |
| GET | `/auth/google/start` | Signed in, 200 with the Google sign-in `url`; 503 if Google isn't set up |
| GET | `/auth/google/callback` | Google redirects here after sign-in; saves tokens, then redirects to the frontend with `?google=connected` |
| DELETE | `/auth/google` | Signed in, 204; forgets your Google tokens |
| POST | `/tasks/{task_id}/calendar` | Signed-in owner, 200 with `event_id`; adds a 30-minute event at the due date (once per task). 422 without a due date, 409 if Google isn't connected. Deleting the task also deletes the event |
| WS | `/ws/tasks` | Signed-in owner, live "tasks changed" notifications (see below) |

Both roles use the same owner-scoped task routes. A task owned by someone else,
an unowned task, and a nonexistent task all return 404 on item routes. Existing
unowned rows stay in PostgreSQL and are excluded from task listings. The API
assigns new tasks to the authenticated user and rejects a request body containing
`user_id` with 422.

POST and PUT accept the same fields. Titles are trimmed and must contain 1–255
characters. Status is a trimmed string of 1–50 characters, defaulting to
`todo`. Description and due date are optional and default to null. PUT replaces
all writable fields while preserving the ID, owner, and creation timestamp. Send
all writable values you want to retain. Use a timezone offset in due dates.

## Technology Stack

| Component | Technology |
| --- | --- |
| Frontend | React |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Authentication | JWT |
| Real-time communication | WebSockets |
| Deployment | Railway (`backend/railway.json`, `frontend/railway.json`) |
| Version control | Git and GitHub |

## API Integrations

| API | Access | Purpose |
| --- | --- | --- |
| [Nager.Date Holiday API](https://date.nager.at/Api) | Public | Display public holidays near task due dates. |
| [Google Calendar API](https://developers.google.com/workspace/calendar/api/guides/overview) | OAuth 2.0 | Allow users to add task deadlines to their calendar. |
| [Resend API](https://resend.com/docs/api-reference/introduction) | API key | Send task reminder emails. |

Our own FastAPI service is also a private API: every task, analytics, and admin endpoint requires a JWT.

## Team Responsibilities

| Student 1 — Kamilo Ramirez (Core Backend) | Student 2 — Dillon Noronha (Frontend & Integrations) |
| --- | --- |
| Set up FastAPI and PostgreSQL | Set up React and frontend routing |
| Implement user authentication and JWT | Build login and registration pages |
| Implement task models and CRUD endpoints | Build task dashboard and forms |
| Implement internal API authorization later | Implement admin functionality and interface later |
| Configure database models and internal API endpoints | Integrate public holidays, Google Calendar, and Resend APIs |
| Implement WebSocket server | Connect WebSocket updates to the UI |
| Build task analytics endpoint | Display task statistics |
| Deploy backend and database | Deploy frontend and connect production services |

**Both students:** Integration testing, debugging, code reviews, documentation, Git commits, and final presentation.

## Development Checklist

- [x] Initialize repository and backend project structure
- [x] Set up database and backend
- [x] Add users/task relationship and Alembic migrations
- [x] Seed 3 fictional users and 12 repeatable development tasks
- [x] Build JWT login
- [x] Build registration
- [x] Implement owner-scoped task CRUD
- [x] Provide a database-backed admin role guard
- [x] Implement the protected admin endpoint and UI
- [x] Build React frontend with login/register pages and protected routes
- [x] Build task dashboard (create, edit, delete, status, stats)
- [x] Connect public holiday API (Nager.Date)
- [x] Connect Google Calendar API
- [x] Connect Resend API (reminder emails)
- [x] Implement owner-scoped WebSocket task notifications
- [x] Connect real-time task notifications to the client
- [x] Add task analytics endpoint (`GET /analytics`)
- [x] Test the application (end-to-end API and browser tests)
- [x] Deploy frontend, backend, and database (Railway)
- [ ] Prepare project presentation and demonstration

## Getting Started — Windows PowerShell

Prerequisites for this checkpoint: Python 3.11 and a running PostgreSQL server.
Install PostgreSQL yourself if needed; no automatic system configuration is used.
The PostgreSQL commands below require its `bin` directory on PATH. Alternatively,
run the SQL in pgAdmin's Query Tool. Node.js and external API credentials are not
needed for this backend checkpoint.

On this machine PostgreSQL 18 is installed. To make its tools available in the
current PowerShell terminal (without changing system configuration):

```powershell
$env:Path = "C:\Program Files\PostgreSQL\18\bin;" + $env:Path
```

From the repository root:

```powershell
Set-Location .\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Do not overwrite an existing `.env` containing your settings.

For a **new installation only**, create the database once using your PostgreSQL
administrator account. Skip this step for the existing `task_manager` database:

```powershell
psql -h localhost -p 5432 -U postgres -d postgres -W -c "CREATE DATABASE task_manager;"
```

Edit `backend/.env` locally and replace `CHANGE_ME` with your password:

```dotenv
DATABASE_URL=postgresql+psycopg://postgres:CHANGE_ME@localhost:5432/task_manager
```

URL-encode special characters in the username/password (for example, `@` becomes
`%40`). `.env` and virtual environments are ignored by Git. An existing
`DATABASE_URL` environment variable takes precedence over `.env`. The application
requires the `postgresql+psycopg` driver prefix and loads `.env` relative to the
backend directory, regardless of the shell's current directory.

### Apply migrations and seed development data

Stop your development server before upgrading. From `backend/`, with `.env` configured:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe scripts/seed.py
.\.venv\Scripts\python.exe scripts/seed.py
.\.venv\Scripts\python.exe -m alembic check
```

Revision `0001_task_baseline` recognizes and validates the original five-column
`tasks` table without rebuilding it, or creates that table on an empty database.
Revision `0002_users_and_task_details` creates users and adds nullable `user_id`,
`due_date`, and `seed_key` columns to tasks, plus a foreign key and unique seed
keys. Legacy tasks keep their original fields and get null new fields. PostgreSQL
runs these changes transactionally. No migration drops, truncates, or resets data.
Unexpected preexisting schemas fail for manual review. Offline migration output
and destructive downgrades are disabled; use reviewed forward migrations.
Do not use `alembic stamp head` to bypass schema changes.

The seed script creates Alex Morgan and Jordan Lee as users and Taylor Brooks as
an admin, all using fictional `example.com` addresses. Each owns four realistic
tasks spanning `todo`, `in_progress`, and `completed`. Due dates are fixed in
November 2026 at 17:00 UTC for reproducibility. All sample password hashes are
NULL. Use the dedicated local demo accounts below for authenticated testing.

Stable `cpsc449:v1:user:*` and `cpsc449:v1:task:*` keys identify sample records.
Reruns update their sample fields while keeping IDs/creation timestamps, never
matching tasks by title. Unrelated records remain untouched. A conflicting email
on an unrelated user, or login credentials on a sample user, causes the whole
transaction to roll back. Database uniqueness constraints and a transaction-scoped
PostgreSQL advisory lock protect against concurrent seed runs. No reset/delete
option is provided. Run this script only against a development database.

### Configure and start the demo

From `backend/`, set `JWT_SECRET` in the server environment or the ignored
`.env`. Generate a random value of at least 32 bytes. For example:

```powershell
$env:JWT_SECRET = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set distinct `DEMO_USER_PASSWORD` and `DEMO_ADMIN_PASSWORD` values (12–1024
characters) in the local environment or ignored `.env`. With `DATABASE_URL`
pointing to a disposable local database and migrations applied:

```powershell
.\.venv\Scripts\python.exe scripts/provision_demo_accounts.py --confirm-local-demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --ws-max-size 4096
```

The provisioning command creates `demo.user@example.com` (`user`) and
`demo.admin@example.com` (`admin`). Reruns update credentials in place and
preserve IDs. A collision with an unrelated account rolls back the pair. The
original sample accounts keep their null password hashes.

API base URL is `http://127.0.0.1:8000`. Open Swagger at
`http://127.0.0.1:8000/docs`. Set `FRONTEND_ORIGINS` to the client origins
that should be allowed to call the API from another origin, for example
`http://localhost:5173,http://127.0.0.1:5173`. Include the scheme and port.
Restart the API after changing its configuration.

### Login and task requests

Send JSON to `POST /auth/login`:

```json
{"email":"demo.user@example.com","password":"<local demo password>"}
```

The 200 response has this shape:

```json
{"access_token":"<redacted>","token_type":"bearer","expires_in":3600}
```

Send `Authorization: Bearer <access_token>` on protected requests. Use
`GET /auth/me` to initialize the client with the current user's ID, name,
email, and role. Incorrect credentials and missing, invalid, or expired
tokens return 401. Invalid request bodies return 422. Login and bearer-token
verification return 503 if the signing key is unavailable. Login and
protected routes return 503 if their database operation fails.

Task responses contain `id`, `title`, `description`, `status`, `created_at`,
`user_id`, and `due_date`. List responses are arrays of the same objects.
A write body may contain `title` (required), `description`, `status`, and
`due_date` (for example, `2026-12-01T17:00:00Z`). There is no owner input.

1. `POST /tasks` with `{"title":"Checkpoint disposable task","description":"CRUD proof"}`.
   Expect 201 and save the returned ID as `taskId`.
2. `GET /tasks` and `GET /tasks/{{taskId}}`. Expect 200 and the same ID.
3. `PUT /tasks/{{taskId}}` with `{"title":"Checkpoint disposable task","status":"completed"}`.
   Expect 200 with the same ID, the new status, and a null description.
4. `DELETE /tasks/{{taskId}}`. Expect 204 with an empty body.
5. `GET /tasks/{{taskId}}` returns 404. `GET /tasks` returns 200 with the ID absent.

Keep tokens and passwords out of screenshots and shared Postman exports.

## Frontend (React) — Windows PowerShell

The React app lives in `frontend/` (Vite + React Router). It needs Node.js 18 or
newer. Start the backend first (above), and make sure `backend/.env` contains:

```dotenv
FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Then, in a second terminal from the repository root:

```powershell
Set-Location .\frontend
npm install
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm run dev
```

Open `http://localhost:5173` and log in with a demo account.

| Page | Who can see it | What it does |
| --- | --- | --- |
| `/login` | Everyone | Email + password login (`POST /auth/login`, then `GET /auth/me`) |
| `/register` | Everyone | Sign-up form for `POST /auth/register`, then logs you in |
| `/` | Signed in | Task dashboard: stats, add/edit/delete, status dropdown, holiday warnings, email reminders, live updates |
| `/admin` | Admins | Table of all users from `GET /admin/users` |

Frontend files:

| File | Purpose |
| --- | --- |
| `src/api.js` | `apiRequest()` helper: adds the bearer token, reads JSON and errors |
| `src/auth.jsx` | Login state (token in `localStorage`, user from `/auth/me`) |
| `src/App.jsx` | Routes plus `ProtectedRoute` and `AdminRoute` |
| `src/useTaskSocket.js` | WebSocket client: sends the token first, reloads tasks on `ready`/`tasks.changed`, reconnects |
| `src/pages/*.jsx` | Login, Register, Dashboard, Admin pages |
| `src/components/*.jsx` | Task form, task row, stats boxes |
| `src/taskUtils.js` | Status labels, counting stats, date helpers, nearby-holiday check |

`AdminRoute` only hides the page in the browser. The real protection is the
backend: `GET /admin/users` uses the `AdminUser` guard and returns 403 to regular
users even if they call it directly.

### Demo script

1. Log in as `demo.user@example.com` in a normal window and in a private window.
2. Add a task due near a holiday (for example Nov 27). Both windows show it with
   a "near Thanksgiving Day" warning, without refreshing.
3. Change its status, edit it, then delete it in one window and watch the other.
4. Log in as `demo.admin@example.com`. The **Admin** link appears and lists all
   users. A regular user has no Admin link, `/admin` redirects them, and calling
   `GET /admin/users` with their token returns 403.

### Third-party API settings (backend/.env)

```dotenv
# Nager.Date (public, no key). Both optional.
NAGER_DATE_BASE_URL=https://date.nager.at/api/v3
DEFAULT_COUNTRY_CODE=US

# Resend (private API key from https://resend.com/api-keys).
RESEND_API_KEY=re_...
# Sender address. onboarding@resend.dev is Resend's test sender.
RESEND_FROM_EMAIL=onboarding@resend.dev
# Optional for demos: send every reminder here instead of the user's email.
# delivered@resend.dev is Resend's test inbox that always accepts mail.
RESEND_TEST_RECIPIENT=delivered@resend.dev
```

The "Email reminder" button is disabled until a task has a due date. On success
it shows the Resend message id. Without `RESEND_API_KEY` it shows "Email
reminders are not set up on the server." Holiday results are cached in memory per year and
country, so Nager.Date is called at most once per year shown.

### Live task updates

Connect to `ws://127.0.0.1:8000/ws/tasks` locally or `wss://<backend-host>/ws/tasks`
over HTTPS. In the browser's open handler, send the raw access token as the first
text frame within five seconds. Keep it out of URLs and logs. On
`{"type":"ready"}`, load `GET /tasks`. On `{"type":"tasks.changed"}`, load
`GET /tasks` again and update the client state. Events carry no task data and
can be coalesced. Refresh after reconnecting to catch up with any missed writes.
On token expiry, sign in again and reconnect. Browser origins must match the
backend origin or be listed in `FRONTEND_ORIGINS`.

To demo, sign in as the same demo user in two sessions. Wait for both to load
their task list. Create, edit, or delete the demo task in session A and show the
change appearing in session B without manual refresh. A different account
receives no notification for those writes.

Task notifications are in memory. Run the demo with one backend instance and
one worker. Multiple instances or workers would need shared event delivery.
Only successful task writes through this API trigger notifications.

### Google Calendar setup (OAuth 2.0)

1. In [Google Cloud Console](https://console.cloud.google.com), create a project and enable the **Google Calendar API**.
2. **Google Auth platform → Get started**: app name `Taskly`, audience **External**. Under **Audience**, add the
   Google accounts that will demo it as **test users**. Under **Data Access**, add the
   `https://www.googleapis.com/auth/calendar.events.owned` scope.
3. **Clients → Create client**, type **Web application**. Add JavaScript origin `http://localhost:5173` and
   redirect URI `http://localhost:8000/auth/google/callback` (add the Railway URLs too once deployed).
4. Put the values in `backend/.env` (never commit them):

```dotenv
GOOGLE_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-...
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback
```

5. Run `python -m alembic upgrade head` (adds the `google_tokens` table) and restart uvicorn.
   The dashboard then shows **Connect Google Calendar**, and each task with a due date gets **Add to Calendar**.

Tokens are stored on the backend in `google_tokens` (one row per user) and refreshed automatically.
After sign-in, Google sends the browser back to the first origin in `FRONTEND_ORIGINS`.

## Deployment (Railway)

Three Railway services in one project: **Postgres**, **backend**, and **frontend**.
Both app folders already have a `railway.json`, so Railway knows how to build and start them.

1. **Postgres:** add Railway's PostgreSQL database to the project.
2. **backend:** new service from this GitHub repo, root directory `backend`.
   Set these variables:

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | `postgresql+psycopg://${{Postgres.PGUSER}}:${{Postgres.PGPASSWORD}}@${{Postgres.PGHOST}}:${{Postgres.PGPORT}}/${{Postgres.PGDATABASE}}` (the app needs the `+psycopg` prefix, so don't paste Railway's plain `DATABASE_URL`) |
   | `JWT_SECRET` | a new random value: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
   | `FRONTEND_ORIGINS` | the frontend's public URL, e.g. `https://task-frontend.up.railway.app` |
   | `RESEND_API_KEY`, `RESEND_FROM_EMAIL`, `RESEND_TEST_RECIPIENT` | Resend settings (see above) |
   | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | from the Google OAuth client |
   | `GOOGLE_REDIRECT_URI` | `https://<backend>.up.railway.app/auth/google/callback` (also add it, and the frontend URL as a JS origin, to the OAuth client) |

   In **Settings → Config-as-code**, set the config file path to `/backend/railway.json`
   (Railway does not look inside the root directory for it). That file runs `alembic upgrade head` before each deploy, then
   starts uvicorn on Railway's `$PORT` with **one worker** (live updates are in
   memory). Railway checks `GET /health/db` before switching traffic.
   Generate a public domain under the service's Networking settings.
3. **frontend:** new service from the same repo, root directory `frontend`.
   Set `VITE_API_BASE_URL` to the backend's public `https://` URL (no trailing
   slash). Vite bakes it in at build time, so redeploy after changing it.
   Set its config file path to `/frontend/railway.json`, which runs `npm run build` and serves the result with
   `npm start` (Vite preview on `$PORT`).
4. Put the frontend's public URL in the backend's `FRONTEND_ORIGINS` and redeploy
   the backend. The browser then uses `wss://` for live updates automatically.
5. Optional demo logins: in the backend service's shell, set `DEMO_USER_PASSWORD`
   and `DEMO_ADMIN_PASSWORD` and run
   `python scripts/provision_demo_accounts.py --confirm-local-demo`.

Check after deploying: `GET https://<backend>/health/db` returns 200, the
frontend login works, and two browser windows update each other live.

### Verify seed counts and relationships

Run these queries in pgAdmin, or connect using
`psql -h localhost -p 5432 -U postgres -d task_manager -W`:

```sql
SELECT version_num FROM alembic_version;
SELECT id, name, email, role, password_hash IS NULL AS no_login, seed_key
FROM users ORDER BY id;
SELECT count(*) AS seeded_users FROM users
WHERE starts_with(seed_key, 'cpsc449:v1:user:'); -- 3
SELECT count(*) AS seeded_tasks FROM tasks
WHERE starts_with(seed_key, 'cpsc449:v1:task:'); -- 12
SELECT u.name, count(t.id) AS sample_tasks
FROM users u LEFT JOIN tasks t ON t.user_id = u.id
  AND starts_with(t.seed_key, 'cpsc449:v1:task:')
WHERE starts_with(u.seed_key, 'cpsc449:v1:user:')
GROUP BY u.id, u.name ORDER BY u.id; -- 4 each
SELECT t.id, t.title, t.status, t.due_date, u.name, t.seed_key
FROM tasks t LEFT JOIN users u ON u.id = t.user_id ORDER BY t.id;
SELECT count(*) AS orphaned_tasks FROM tasks t
LEFT JOIN users u ON u.id = t.user_id
WHERE t.user_id IS NOT NULL AND u.id IS NULL; -- 0
```

Secrets such as database passwords, JWT signing keys, OAuth client secrets, and Resend API keys must be stored in environment variables and **must not be committed to GitHub**.

## Environment Variables

| Variable | Where | Required | Purpose |
| --- | --- | --- | --- |
| `DATABASE_URL` | backend | Yes | PostgreSQL URL with the `postgresql+psycopg://` prefix |
| `JWT_SECRET` | backend | Yes | Random secret (32+ bytes) for signing login tokens |
| `FRONTEND_ORIGINS` | backend | Yes for the browser | Comma-separated allowed frontend URLs (CORS). The first one is where Google sign-in returns to |
| `DEMO_USER_PASSWORD`, `DEMO_ADMIN_PASSWORD` | backend | Only for demo accounts | Used by `scripts/provision_demo_accounts.py` |
| `NAGER_DATE_BASE_URL`, `DEFAULT_COUNTRY_CODE` | backend | No | Holiday API address and default country (`US`) |
| `RESEND_API_KEY`, `RESEND_FROM_EMAIL`, `RESEND_TEST_RECIPIENT` | backend | For reminders | Resend key, sender, and optional test inbox |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | backend | For Google Calendar | OAuth client values from Google Cloud |
| `VITE_API_BASE_URL` | frontend | Yes | Backend URL, baked in at build time |

Templates: `backend/.env.example` and `frontend/.env.example`. Real values go in `backend/.env` and
`frontend/.env.local` locally (both ignored by Git), or in Railway's Variables tab when deployed.

## Known Limitations

- **One backend worker:** live updates are kept in memory, so the API must run as one instance with one worker. Scaling out would need Redis or another shared message bus.
- **Google Calendar is in Testing mode:** only Google accounts added as test users can connect. Publishing the app would need Google's verification.
- **Resend test sender:** reminders go from `onboarding@resend.dev`, and in the demo they go to `RESEND_TEST_RECIPIENT`. Sending to real users needs a verified domain.
- **Calendar sync is one-way:** editing or deleting a task updates or deletes its Google Calendar event, but changes made in Google Calendar don't come back to Taskly.
- **No password reset or email verification.** Admin accounts can only be created with the provisioning script.
- **Holidays are US by default** (the API accepts `?country=XX`, but the dashboard always uses the default).

## Project Scope

The initial version will **not** include AI-generated tips, shared team workspaces, chat, complex notifications, or drag-and-drop boards. The priority is meeting the course requirements with a small, functional application.

## Course

CPSC 449 — Web Back-End Engineering  
Semester Project — Kamilo Ramirez and Dillon Noronha
