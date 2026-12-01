# Standalone Desktop Edition & Online Quota Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and package a zero-install Windows standalone desktop edition (`酒店优选智能体.exe`, BYOK multi-provider LLM config, local SQLite storage, dynamic cloud hotel catalog sync) alongside an online website 5-turns/day quota cap and download distribution on `121.40.53.43`.

**Architecture:** A single unified FastAPI + React codebase switches cleanly via `APP_MODE=server | desktop`. `server` mode enforces a composite IP + user 5-turns/day quota (`daily_quotas` table) and exposes read-only Gzipped `/api/hotels/meta` & `/api/hotels/catalog` endpoints; `desktop` mode runs locally on `127.0.0.1` backed by `<exe_dir>/data/hotelpick.db` (SQLite) and `<exe_dir>/data/llm_config.json`, mounts `/api/desktop/*` for visual API configuration & one-click hotel catalog upsert sync, serves the standalone `desktop.html` workbench directly via FastAPI, and compiles via PyInstaller `--onedir` into `HotelPick-Desktop-Win64.zip`.

**Tech Stack:** FastAPI, SQLAlchemy 2.0 (MySQL 8 & SQLite), httpx, Pydantic Settings, PyInstaller 6, Vite 5 MPA, React 18, Nginx.

**Spec:** `docs/superpowers/specs/2026-11-29-standalone-desktop-design.md`

## Global Constraints

- Zero new runtime Python packages in `backend/requirements.txt` and zero new npm packages in `官网/package.json` (packaging uses host `C:\Users\Xiaoguo Lu\anaconda3\Scripts\pyinstaller.exe` or venv build tooling).
- `APP_MODE=server` MUST NEVER mount `/api/desktop/*` routes or expose any server API keys.
- User API keys entered in `desktop` mode are stored strictly in `<exe_dir>/data/llm_config.json` and never transmitted to `121.40.53.43`.
- Online quota in `APP_MODE=server` enforces max 5 completed `/api/chat` or `/api/chat/stream` turns per Beijing calendar day (`UTC+8`) across BOTH client IP and logged-in `user_id`.
- Preserve contact email `18316821570@163.com`, `<meta name="theme-color" content="#F4F1E4" />`, and trade/data compliance disclaimers.
- Package all `.zip` archives using Python `zipfile` with POSIX `/` forward-slash paths; never bundle `backend/.env` into any archive.

---

### Task 1: Dual-Mode Backend Core, Paths, Multi-Provider LLM Config, and Dynamic Hotel Seed/Upsert

**Files:**
- Create: `backend/app/core/paths.py`
- Create: `backend/app/services/llm_config.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/db/session.py`
- Modify: `backend/app/db/seed.py`
- Modify: `backend/app/services/agent.py`
- Modify: `backend/app/services/llm.py`
- Test: `backend/tests/test_desktop_and_quota.py`

**Interfaces:**
- Produces:
  - `paths.bundle_dir() -> Path` (read-only bundled assets root, PyInstaller `_MEIPASS` aware)
  - `paths.user_data_dir() -> Path` (writable `<exe_dir>/data` or `backend/data` directory)
  - `llm_config.LLMConfig(provider: str, api_key: str, base_url: str, model: str)`
  - `llm_config.normalize_base_url(url: str) -> str`
  - `llm_config.get_active_llm_config() -> Optional[LLMConfig]`
  - `llm_config.save_desktop_llm_config(provider: str, api_key: Optional[str], base_url: str, model: str) -> LLMConfig`
  - `llm_config.mask_api_key(key: str) -> str`
  - `seed.upsert_hotels(db: Session, items: list[dict]) -> tuple[int, int]` returning `(added, updated)`

- [ ] **Step 1: Write failing unit tests for URL normalization, desktop LLM config persistence, and hotel upsert**

```python
# backend/tests/test_desktop_and_quota.py
from app.core import paths
from app.db.seed import upsert_hotels
from app.db.session import SessionLocal
from app.services.llm_config import (
    get_active_llm_config,
    mask_api_key,
    normalize_base_url,
    save_desktop_llm_config,
)


def test_llm_config_normalize_and_save(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTELPICK_DATA_DIR", str(tmp_path))
    assert normalize_base_url("https://api.deepseek.com/chat/completions/") == "https://api.deepseek.com"
    assert normalize_base_url("https://dashscope.aliyuncs.com/compatible-mode/v1/") == (
        "https://dashscope.aliyuncs.com/compatible-mode/v1"
    )

    saved = save_desktop_llm_config(
        provider="qwen",
        api_key="sk-test-1234567890",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        model="qwen-plus",
    )
    assert saved.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"
    assert mask_api_key(saved.api_key) == "sk-t****7890"

    # Updating model with empty api_key preserves existing key
    updated = save_desktop_llm_config(
        provider="qwen",
        api_key="",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model="qwen-max",
    )
    assert updated.api_key == "sk-test-1234567890"
    assert updated.model == "qwen-max"


def test_upsert_hotels_adds_new_city_and_updates_existing():
    sample = [
        {
            "id": "sz-test-1",
            "city": "深圳",
            "area": "南山区",
            "name": "深圳湾测试酒店",
            "star": 4,
            "price": 460,
            "rating": 4.8,
            "reviewCount": 1200,
            "distMetro": 260,
            "facilities": ["WiFi", "含早餐", "健身房"],
            "facilityFit": 85,
            "sentiment": 88,
            "prefMatch": 82,
            "sourceLevel": "L1",
            "sourceNote": "携程实采",
            "sourceUrl": "https://hotels.ctrip.com/hotels/999999.html",
            "collectedAt": "2026-11-29",
        }
    ]
    with SessionLocal() as db:
        added, updated = upsert_hotels(db, sample)
        assert added == 1 and updated == 0
        sample[0]["price"] = 430
        added2, updated2 = upsert_hotels(db, sample)
        assert added2 == 0 and updated2 == 1
```

- [ ] **Step 2: Run pytest to verify new tests fail**

Run: `Set-Location "backend"; .\.venv\Scripts\python.exe -m pytest tests/test_desktop_and_quota.py -v --basetemp "..\.tmp_pytest"`
Expected: FAIL (`ModuleNotFoundError: No module named 'app.core.paths'`)

- [ ] **Step 3: Implement `paths.py`, `llm_config.py`, `config.py` updates, `seed.py` upsert, and wire `agent.py` & `llm.py`**

Create `backend/app/core/paths.py` separating PyInstaller `sys._MEIPASS` read-only assets from `HOTELPICK_DATA_DIR` / `<exe_dir>/data` writable storage. Update `config.py` with `app_mode`, `daily_free_chat_limit`, `catalog_sync_base_url`, `llm_api_key`, `llm_base_url`, `llm_model`, and automatic SQLite fallback in `desktop` mode. Update `seed.py` to read from `bundle_dir() / "app" / "data" / "hotels.json"`, preserve `sourceLevel`/`sourceNote`/`sourceUrl`/`collectedAt`, and expose `upsert_hotels(db, items)`. Update `agent.py` and `llm.py` to read credentials via `get_active_llm_config()` and dynamically include distinct DB cities in `llm.py`.

- [ ] **Step 4: Run pytest to verify Task 1 tests pass**

Run: `Set-Location "backend"; .\.venv\Scripts\python.exe -m pytest -v --basetemp "..\.tmp_pytest"`
Expected: PASS

---

### Task 2: Daily 5-Turn Quota, Public Hotel Catalog API, and Desktop Local API Routes

**Files:**
- Create: `backend/app/models/quota.py`
- Create: `backend/app/services/quota.py`
- Create: `backend/app/api/routes_hotels.py`
- Create: `backend/app/api/routes_desktop.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/api/routes_chat.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/test_smoke.py`
- Test: `backend/tests/test_desktop_and_quota.py`

**Interfaces:**
- Produces:
  - `GET /api/quota` → `{enabled, limit, used, remaining, download_url}`
  - `GET /api/hotels/meta` → `{total, cities, latest_collected_at}`
  - `GET /api/hotels/catalog` → `{total, cities, latest_collected_at, hotels}` (Gzipped, 6 req/min per IP in server mode)
  - `GET /api/desktop/status`, `PUT /api/desktop/llm-config`, `POST /api/desktop/test-llm`, `POST /api/desktop/sync-hotels`, `PUT /api/desktop/prefs`, `GET /api/desktop/sessions`, `DELETE /api/desktop/sessions/{session_id}` (mounted ONLY when `app_mode == "desktop"`, plus SPA static mount if `desktop_static/` exists)

- [ ] **Step 1: Add failing tests for 5-turn quota enforcement (guest + user anti-bypass), desktop unlimited mode, catalog export, and desktop sync endpoint**

Append tests to `backend/tests/test_desktop_and_quota.py` verifying:
1. `server` mode with `daily_free_chat_limit=5`: 5 `/api/chat` calls succeed (`remaining` drops `5 -> 0`), 6th returns `429` with `code="QUOTA_EXCEEDED"`; registering/logging in from the same IP still returns `429` on turn 6.
2. `GET /api/hotels/meta` and `GET /api/hotels/catalog` return complete hotel snapshots including newly added cities.
3. Creating a desktop app instance (`create_app(mode_override="desktop")` or `APP_MODE=desktop`): requires LLM key (`400` when missing), manages `/api/desktop/llm-config`, `/api/desktop/prefs`, `/api/desktop/sessions`, and syncs new cities from a mocked `/api/hotels/catalog` payload without quota limits.

- [ ] **Step 2: Run pytest to verify Task 2 tests fail**

Run: `Set-Location "backend"; .\.venv\Scripts\python.exe -m pytest tests/test_desktop_and_quota.py -v --basetemp "..\.tmp_pytest"`
Expected: FAIL (`404` on `/api/quota`, `/api/hotels/meta`, `/api/desktop/status`)

- [ ] **Step 3: Implement `quota.py` model & service, `routes_hotels.py`, `routes_desktop.py`, `routes_chat.py` quota hook, and `main.py` factory**

Implement `DailyQuota` model (`quota_date`, `scope_key`, `used_count`), `extract_client_ip(request)` (trusting `X-Real-IP` / `X-Forwarded-For` only from loopback `127.0.0.1`/`::1`), `check_quota_or_raise(db, client_ip, user_id)`, and `consume_quota(db, client_ip, user_id)` in `routes_chat.py` (`/api/chat`, `/api/chat/stream`, and `GET /api/quota`). Add `GZipMiddleware(minimum_size=1000)` and `create_app()` in `main.py` mounting `desktop_router` + `StaticFiles` only when `settings.app_mode == "desktop"`. Set `os.environ.setdefault("DAILY_FREE_CHAT_LIMIT", "0")` in `tests/test_smoke.py` so existing multi-round smoke tests remain isolated from quota tests.

- [ ] **Step 4: Run full backend test suite**

Run: `Set-Location "backend"; .\.venv\Scripts\python.exe -m pytest -v --basetemp "..\.tmp_pytest"`
Expected: All existing 14 smoke tests + all new desktop/quota/sync tests PASS.

---

### Task 3: Frontend Standalone Desktop App (`desktop.html`) & Online Website Quota/Download UI

**Files:**
- Create: `官网/desktop.html`
- Create: `官网/src/entries/desktop.jsx`
- Create: `官网/src/pages/DesktopApp.jsx`
- Create: `官网/src/components/ApiConfigModal.jsx`
- Modify: `官网/vite.config.js`
- Modify: `官网/src/lib/api.js`
- Modify: `官网/src/components/Navbar.jsx`
- Modify: `官网/src/pages/Home.jsx`
- Modify: `官网/src/pages/Demo.jsx`
- Modify: `官网/src/components/DemoChat.jsx`
- Modify: `官网/src/styles/pages.css`

**Interfaces:**
- Consumes: `/api/quota`, `/api/hotels/meta`, `/api/desktop/status`, `/api/desktop/llm-config`, `/api/desktop/test-llm`, `/api/desktop/sync-hotels`, `/api/desktop/prefs`, `/api/desktop/sessions`
- Produces:
  - Standalone `dist/desktop.html` (pure desktop workbench: top header with provider status + hotel sync button with cloud update badge + preferences modal + `ApiConfigModal` with DeepSeek/Qwen/Kimi/GLM/Custom presets & live connectivity test + local session history sidebar + unlimited `DemoChat`)
  - Website download entries (`Home.jsx`, `Navbar.jsx`, `Demo.jsx`) linking to `/downloads/HotelPick-Desktop-Win64.zip`
  - Website quota badge (`今日剩余 X / 5 次`) and `429 QUOTA_EXCEEDED` inline download card in `DemoChat.jsx`

- [ ] **Step 1: Add API client methods and build `ApiConfigModal.jsx` + `DesktopApp.jsx` + `desktop.html`**

Add `getQuota`, `getHotelsMeta`, `desktopStatus`, `desktopSaveLlm`, `desktopTestLlm`, `desktopSyncHotels`, `desktopSavePrefs`, `desktopSessions`, `desktopDeleteSession` to `官网/src/lib/api.js` (ensuring `429` error preserves structured `detail` and `code` / `download_url`). Create `desktop.html`, `src/entries/desktop.jsx`, `ApiConfigModal.jsx`, and `DesktopApp.jsx`; register `'desktop'` in `vite.config.js`.

- [ ] **Step 2: Upgrade `DemoChat.jsx`, `Demo.jsx`, `Home.jsx`, and `Navbar.jsx` for online quota & desktop download**

Update `DemoChat.jsx` (`desktopMode` prop): in online mode, fetch & refresh `api.getQuota()`, show `今日体验：剩余 X / 5 次` in header, and render a rich download card when `err.status === 429`; in `desktopMode`, trigger `onRequireApiKey` if backend returns `400` unconfigured key. Add crisp `下载桌面版` entries in `Navbar.jsx`, `Home.jsx`, and `Demo.jsx`.

- [ ] **Step 3: Build frontend and verify bundle output**

Run: `Set-Location "官网"; npm run build`
Expected: `dist/desktop.html` plus all 11 website HTML pages compile cleanly with zero errors.

---

### Task 4: Export Live 6-City Hotel Data, Build `酒店优选智能体.exe`, and Local Smoke Test

**Files:**
- Create: `backend/desktop_main.py`
- Create: `scripts/package_desktop.py`
- Modify: `backend/app/data/hotels.json`

- [ ] **Step 1: Export current 6-city real hotel snapshots from `121.40.53.43` MySQL into `backend/app/data/hotels.json`**

Fetch current rows from production `hotelpick.hotels` over SSH and write formatted UTF-8 JSON to `backend/app/data/hotels.json` so the desktop edition ships with the complete existing 6-city dataset out of the box.

- [ ] **Step 2: Create `backend/desktop_main.py` launcher and `scripts/package_desktop.py` build script**

`desktop_main.py` sets `APP_MODE=desktop`, prepares `<exe_dir>/data`, picks a free port on `127.0.0.1` (`18765..18795`), launches `uvicorn` programmatically (`app` instance directly, avoiding string-import issues in frozen PyInstaller binaries), polls `/api/health` in a background thread to open the default browser, and prints a friendly Chinese console banner. `package_desktop.py` copies `官网/dist` assets needed by `desktop.html` into `backend/app/desktop_static/` (setting `/` root route to serve `desktop.html`), runs PyInstaller `--onedir --contents-directory _internal --name 酒店优选智能体`, writes `使用说明.txt`, and zips POSIX `官网/public/downloads/HotelPick-Desktop-Win64.zip` (or copies directly into `官网/dist/downloads/HotelPick-Desktop-Win64.zip`).

- [ ] **Step 3: Execute `酒店优选智能体.exe` locally in headless/no-browser test mode to verify binary integrity**

Start the compiled `酒店优选智能体.exe` (`HOTELPICK_NO_BROWSER=1`) on a local port, query `GET /`, `GET /api/health`, `GET /api/desktop/status`, `GET /api/hotels/meta`, verify `data/hotelpick.db` was auto-created and seeded with the real 6-city hotels, then terminate cleanly.

---

### Task 5: Full-Stack Deployment to `121.40.53.43` and End-to-End Live Verification

**Files:**
- Package: `hotelpick-backend.zip` (excluding `.env`, `.venv`, `desktop_static`, `build`, `dist`, `data/hotelpick.db`)
- Package: `官网/deploy/hotel-agent-site-dist.zip` (including `downloads/HotelPick-Desktop-Win64.zip`)

- [ ] **Step 1: Repackage backend and frontend deployment archives**

Verify `hotelpick-backend.zip` has updated `hotels.json` + quota/catalog routes and zero `.env`/`.venv`/binary bloat; verify `hotel-agent-site-dist.zip` includes all HTML pages + `downloads/HotelPick-Desktop-Win64.zip`.

- [ ] **Step 2: Deploy backend + Nginx `X-Real-IP` check + frontend + desktop zip to `121.40.53.43`**

Stream `hotelpick-backend.zip` and `hotel-agent-site-dist.zip` over SSH, ensure Nginx passes `X-Real-IP $remote_addr`, restart `hotelpick-backend` & reload `nginx`.

- [ ] **Step 3: Run live E2E verification on `121.40.53.43` (with automatic test quota cleanup)**

Verify on production:
1. `GET /api/hotels/meta` & `GET /api/hotels/catalog` return 200 with full 6-city dataset;
2. `GET /api/quota` returns `{enabled: true, limit: 5, remaining: 5}`;
3. `HEAD /downloads/HotelPick-Desktop-Win64.zip` returns `HTTP 200` with expected Content-Length;
4. All website routes return `HTTP 200`.
