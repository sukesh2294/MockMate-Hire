# MockMate Hire 2.0 — Day 0 Pre-Flight Verification Report

**Date:** 2026-12-20  
**Mode:** Verification-only (zero production code edits, zero schema changes, zero `alembic stamp`/`upgrade`, zero credential exposure)  
**Pre-flight verdict for Sprint 2 Batch 1 (`AIClient` foundation):** **Conditional GO** — proceed with Batch 1 once `GEMINI_MODEL` timeout/retry settings and `config.py`'s default model (`gemini-2.0-flash` → supported model) are aligned. Resolve blockers below before **Batch 2 (migrations)** and **Batch 6 (voice/RAG cutover)**.

---

## 1. SQLite Backup Result

- **Backup created:** `backend/MockMate.backup_20261220_200749.db` (via SQLite online backup API; no existing backup overwritten).
- **Size:** `163,840` bytes (matches original `backend/MockMate.db`: `163,840` bytes).
- **Integrity check (`PRAGMA integrity_check`):** Original = `ok` | Backup = `ok`.
- **Row count parity:** `COUNTS_MATCH = True` across all 10 tables:
  - `users`: 2 | `interviews`: 2 | `questions`: 8 | `interview_sessions`: 24 | `answers`: 5
  - `reports`: 0 | `recordings`: 0 | `resume_data`: 2 | `practice_sessions`: 9 | `practice_logs`: 19
- **Local `alembic_version`:** `None` (table does not exist yet — expected; NOT stamped during Day 0).
- **Original database preserved:** Untouched.

---

## 2. Supabase PostgreSQL Connection & Schema Result

- **Configured `DATABASE_URL` in `backend/.env`:** Scheme is **`sqlite+aiosqlite`** pointing to local **`MockMate.db`** (`DB_HOST_IS_SUPABASE = False`, `DB_HOST_IS_POOLER = False`).
- **Other env files / shell env checked (key names only):**
  - `backend/livekit-agent/.env.local`: no DB keys.
  - `Frontend/.env`: no DB keys *(note: `python-dotenv` emitted a parse warning on line 6 — review formatting manually without committing secrets)*.
  - Current shell environment: no `DATABASE`/`POSTGRES`/`SUPABASE`/`PG*` keys.
- **Result:** **No Supabase PostgreSQL URL is currently configured in this workspace**, so `SELECT 1`, PostgreSQL version, and remote table inventory **could not be executed** (BLOCKER if Sprint 2 targets Supabase directly).
- **SQLAlchemy config inspected (`backend/app/db/session.py`):** Uses `create_async_engine(settings.DATABASE_URL, future=True, echo=False)` and `async_session` (`expire_on_commit=False`). Note: `asyncpg==0.27.0` is installed in `.venv` (older than `requirements.txt`'s `>=0.29.0`), and `psycopg2-binary` is not installed.

---

## 3. Alembic Migration Inspection & PostgreSQL Recommendation

- **Migration files present:** `backend/alembic/versions/0001_baseline_existing_tables.py` only (non-destructive: inspects existing tables, creates only missing tables, no-op `downgrade()`).
- **Local SQLite migration state:** Unstamped (`alembic_version` table absent); all 10 tables exist and match `0001_baseline` columns.
- **Supabase PostgreSQL migration state:** Not reachable / not configured.
- **Note on legacy SQL:** `backend/migrations/0001_initial.sql` is stale (PostgreSQL-only DDL missing `practice_sessions` and `practice_logs`, whereas `0001_baseline_existing_tables.py` includes all 10 ORM tables).

### Recommended Initial PostgreSQL Migration Procedure (Once `DATABASE_URL` Points to Supabase)
1. **Verify connectivity first** (read-only `SELECT 1`, `SELECT version()`, list `information_schema.tables` where `table_schema = 'public'`).
2. **If Supabase `public` schema is empty:** Run `alembic upgrade head` (creates all 10 baseline tables + `alembic_version` cleanly).
3. **If Supabase already has tables matching the 10 models:** Back up the database first, verify column parity against `0001_baseline_existing_tables.py`, then run `alembic stamp 0001_baseline` (do **not** use `create_all`).
4. **If Supabase has a partial legacy schema (e.g., from `0001_initial.sql` missing `practice_*` tables):** Back up first, run `alembic upgrade head` (safe because `0001_baseline` checks `_existing_tables()` and creates only missing tables), then verify `alembic_version == 0001_baseline`.
5. **Before running async migrations against Supabase Transaction Pooler (port 6543):** Use the **direct connection (port 5432)** or **session pooler** for Alembic DDL and disable prepared statement caching if transaction pooling is required at runtime.

---

## 4. Live AI Provider Verification (No Model Substitution, No Secret Output)

### `pytest -m live -v` Note
- Initial sandboxed run failed to reach external hosts (expected sandbox network isolation).
- Unsandboxed run of `pytest -m live -v` passed `test_live_provider_configuration_summary` and then stalled inside `test_live_gemini_llm_connectivity` because `test_live_integration.py` did not pass explicit `timeout` / `max_retries=0` to `ChatGoogleGenerativeAI` (cancelled after 60s). **Follow-up remediation:** add explicit `timeout` and `max_retries=0` to `test_live_integration.py` in Batch 1.

### Independent Bounded Live Checks (Real Credentials, Redacted Output)

| Check | Configured Value | Result | Category / Details |
| --- | --- | --- | --- |
| **Gemini `ListModels`** | Credential check | **PASS** (`HTTP 200`) | Confirmed exact supported models below. |
| **Gemini LLM** | `gemini-3.5-flash` (from `backend/.env`) | **FAIL** | `DeadlineExceeded` (`504 Deadline expired before operation could complete` within 15s timeout). Model **IS** listed as supported (`True`). |
| **Gemini fallback check** | `gemini-3.6-flash` (in `graph.py`), `gemini-2.0-flash` (default in `config.py`) | **Model list check only** | `gemini-3.6-flash`: **supported (`True`)**. **`gemini-2.0-flash`: NOT supported (`False`)!** |
| **Gemini Embedding (`graph.py` diff)** | `models/embedding-001` | **FAIL** (`HTTP 404`) | `models/embedding-001 is not found for API version v1beta, or is not supported for embedContent`. |
| **Gemini Embedding (available)** | `gemini-embedding-001` | **PASS** (`dim=3072`) | Supported list: `['gemini-embedding-001', 'gemini-embedding-2', 'gemini-embedding-2-preview']`. |
| **Deepgram Auth (STT)** | `DEEPGRAM_API_KEY` | **PASS** (`HTTP 200`) | Authenticated against `/v1/projects`. (Full streaming WebSocket STT not tested.) |
| **Cartesia TTS** | `sonic-3` (default; `CARTESIA_MODEL` / `CARTESIA_VOICE_ID` unset in `.env`) | **PASS** (`HTTP 200`, `49,040` PCM bytes) | Synthesized `"Audio check."` using default voice ID. |

### Safe Remediation Actions
1. **Update `config.py` default `GEMINI_MODEL`** from unsupported `gemini-2.0-flash` to a supported model (e.g., `gemini-2.5-flash` or `gemini-3.5-flash`, verified with owner) so unset env never causes a 404.
2. **Diagnose `gemini-3.5-flash` 504 timeout:** In Batch 1 `AIClient`, configure explicit timeout + bounded retry and benchmark latency between `gemini-2.5-flash`, `gemini-2.5-flash-lite`, and `gemini-3.5-flash` (especially critical for real-time voice turns!).
3. **Fix embedding model in Batch 6:** Revert `models/embedding-001` → `gemini-embedding-001` (or `EMBEDDING_MODEL` in `Settings`) and rebuild `chroma_store/` so vector dimensions (`3072`) match cleanly.
4. **Add Python 3.12 upgrade to backlog:** `google.api_core` warns Python `3.11.9` hits Google library EOL on `2027-10-24`.

---

## 5. LiveKit Inspection

- **Agent entry point:** `backend/app/agents/agent.py` (active code lines 366–567; lines 1–365 remain commented-out legacy versions).
- **Worker startup command:** `python -m app.agents.agent dev` (from `backend/`).
- **Active `WorkerOptions`:** `entrypoint_fnc=my_agent`, `num_idle_processes=0`, `load_threshold=2.5`, `prewarm_fnc=None`.
- **Required env keys present in `backend/.env`:** `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `DEEPGRAM_API_KEY`, `CARTESIA_API_KEY`, `GOOGLE_API_KEY` (`CARTESIA_MODEL` and `CARTESIA_VOICE_ID` are unset and fall back to verified defaults `sonic-3` / `f786b574-daa5-4673-aa0c-cbe3e8534c02`).
- **Token generation & room handling:** Verified offline in `test_livekit.py` (server-side `identity`, `room_name`, DB ownership checks, TTL enforced). Supports `practice-`, legacy `-int-`, and 36-char UUID prefixes.
- **Deployment references:** Zero in-repo references to `backend/livekit-agent/` in CI, Dockerfiles, `render.yaml`, `railway.toml`, or `Procfile`. Directory **not deleted**.
- **End-to-end voice status:** **NOT verified.** Live WebRTC join, bidirectional audio, STT streaming transcript, TTS playback, answer persistence, and session completion require running the agent worker + browser/client against LiveKit Cloud (scheduled for Batch 6).

---

## 6. `backend/app/agents/graph.py` Preservation Confirmation

- **Status:** Preserved completely untouched — not staged, reverted, rewritten, or formatted.
- **Current `git diff --stat backend/app/agents/graph.py`:** `1 file changed, 26 insertions(+), 39 deletions(-)` (identical to Phase 0 / Sprint 1 / Sprint 1.1).
- **Coordination required before Batch 6:**
  1. Owner must confirm whether to revert `models/embedding-001` (verified `404`) back to `gemini-embedding-001` (verified `PASS dim=3072`).
  2. Owner must confirm target Gemini model (`gemini-2.5-flash` vs. `gemini-3.5-flash` vs. `gemini-3.6-flash`) based on voice latency benchmarking.
  3. Existing `asyncio.to_thread` fix on `company_info_tool` should be kept during Batch 6 refactor.

---

## 7. Exact Blockers & Go / No-Go Recommendation

### Blockers
1. **No Supabase PostgreSQL URL configured** (`DATABASE_URL` points to local SQLite) — blocks remote Postgres connectivity/migration verification (**does not** block Batch 1).
2. **`models/embedding-001` returns HTTP 404** in `graph.py` — blocks RAG queries (**does not** block Batch 1; must fix before Batch 6).
3. **`gemini-3.5-flash` returned `504 DeadlineExceeded`** at 15s timeout — needs latency test / model choice verification before trusting it for real-time voice or synchronous API endpoints.
4. **`config.py` default `gemini-2.0-flash` is unsupported** by the credential (`ListModels` = `False`) — must fix in Batch 1.
5. **No `timeout` / `max_retries=0`** in `tests/test_live_integration.py` — caused `pytest -m live` to hang past 60s; fix in Batch 1.

### Recommendation
- **Sprint 2 Batch 1 (`AIClient`, `AIError`, telemetry, versioned prompts): CONDITIONAL GO.** Start Batch 1 immediately with: (a) fixing `config.py`'s default `GEMINI_MODEL` to a verified supported model, (b) enforcing explicit timeouts & bounded retries in `AIClient`, and (c) adding timeout bounds to `test_live_integration.py`.
- **Sprint 2 Batch 2 (Alembic migration `0002`): HOLD for Supabase target** until the Supabase `DATABASE_URL` is provided and verified read-only (safe to develop & test on SQLite copy/temp DB in the meantime).
- **Sprint 2 Batch 6 (RAG + Voice cutover): HOLD** until `graph.py` diff owner coordination fixes `models/embedding-001` → `gemini-embedding-001` and selects a low-latency Gemini model.
