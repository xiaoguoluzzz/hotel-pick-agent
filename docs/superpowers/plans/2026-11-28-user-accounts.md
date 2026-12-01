# User Accounts System Implementation Plan

> **For agentic workers:** Implementing inline task-by-task with TDD verification and full-stack deployment to `121.40.53.43`.

**Goal:** Add self-service email + password user accounts (`users` table, `scrypt` password hashing, versioned HMAC Bearer tokens) with guest trial compatibility, standalone MPA `login.html` and `account.html`, logged-in chat history sidebar on `demo.html`, synced site compliance copy, and live full-stack deployment.

**Architecture:** Zero new third-party Python dependencies—password hashing uses stdlib `hashlib.scrypt`, tokens reuse and generalize HMAC-SHA256 signing into `app/core/security.py` with `scope` isolation and `token_version` invalidation. Existing `sessions` table gains nullable `user_id` and `title` via an idempotent startup schema check (`app/db/migrate.py`). Frontend MPA pages share login state via `localStorage` (`src/lib/auth.js`) synced against `GET /api/auth/me`.

**Tech Stack:** FastAPI, SQLAlchemy 2.0, PyMySQL / SQLite, Python 3.12 stdlib (`hashlib.scrypt`, `hmac`), pytest, Vite 5 MPA, React 18.

**Spec:** `docs/superpowers/specs/2026-11-28-user-accounts-design.md`

## Global Constraints
- Zero new third-party packages in `backend/requirements.txt` and `官网/package.json`.
- Zero destructive DB operations on production MySQL (`ensure_schema` uses idempotent `ALTER TABLE`).
- Preserve guest anonymous trial (`POST /api/chat` and `/api/chat/stream` work without `Authorization`).
- Keep contact email `18316821570@163.com` and existing `/admin` admin-token isolation intact.
- Never bundle `backend/.env`, `.venv`, or `__pycache__` into `hotelpick-backend.zip`.

---

### Task 1: Backend Core Security, Config, Models, and Idempotent Migration
**Files:**
- Modify: `backend/app/core/config.py`, `backend/app/models/chat.py`, `backend/app/models/__init__.py`
- Create: `backend/app/core/security.py`, `backend/app/models/user.py`, `backend/app/db/migrate.py`, `backend/app/api/deps.py`, `backend/app/schemas/auth.py`

### Task 2: Auth Routes, Session Ownership/History APIs, and Pytest Suite
**Files:**
- Create: `backend/app/api/routes_auth.py`
- Modify: `backend/app/api/routes_chat.py`, `backend/app/api/routes_messages.py`, `backend/app/main.py`
- Test: `backend/tests/test_smoke.py` (`pytest -q`)

### Task 3: Frontend Auth State, API Client, Navbar, `login.html`, and `account.html`
**Files:**
- Create: `官网/src/lib/auth.js`, `官网/login.html`, `官网/account.html`, `官网/src/entries/login.jsx`, `官网/src/entries/account.jsx`, `官网/src/pages/Login.jsx`, `官网/src/pages/Account.jsx`
- Modify: `官网/vite.config.js`, `官网/public/sitemap.xml`, `官网/src/lib/api.js`, `官网/src/components/PageShell.jsx`, `官网/src/components/Navbar.jsx`, `官网/src/styles/components.css`, `官网/src/styles/pages.css`

### Task 4: Demo Workbench History Sidebar & Full-Site Copy Alignment
**Files:**
- Modify: `官网/src/components/DemoChat.jsx`, `官网/src/pages/Demo.jsx`, `官网/src/pages/Home.jsx`, `官网/src/pages/About.jsx`, `官网/src/pages/Faq.jsx`, `官网/src/pages/Safety.jsx`, `官网/src/pages/Privacy.jsx`, `官网/src/pages/Terms.jsx`, `官网/src/components/Footer.jsx`, `官网/src/data/content.js`

### Task 5: Build, Visual Inspection, Packaging, and Full-Stack Deployment
**Steps:**
- Run `pytest -q` in `backend/`
- Run `npm run build` in `官网/` and inspect `login.html`, `account.html`, `demo.html` in headless Chrome
- Repackage clean `hotelpick-backend.zip` (no `.env`/`.venv`) and POSIX `hotel-agent-site-dist.zip`
- Upload and deploy both backend & frontend to `121.40.53.43`, restart `hotelpick-backend`, verify live register/login/chat/sessions/account cleanup end-to-end
