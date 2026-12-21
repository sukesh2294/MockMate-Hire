# MockMate Hire 2.0 — Integration, Security & Performance Test Results

**Date:** 2026-12-21
**Environment:** Local Windows 11, Python 3.11.9 (`backend/.venv`), real credentials in `backend/.env` (never printed or logged).

## 1. Live External Provider Smoke Tests (`pytest -m live -v`)

| Provider / Test | Status | Evidence / Latency |
| --- | --- | --- |
| `test_live_provider_configuration_summary` | PASS | Explicit provider settings resolved (`deepgram` / `gemini` / `cartesia`). |
| `test_live_provider_config_presence_only` | PASS | Required provider keys present. |
| `test_live_gemini_embedding_connectivity` (`gemini-embedding-001`) | PASS | Live embedding vector returned. |
| `test_live_deepgram_stt_connectivity` | PASS | Live `GET https://api.deepgram.com/v1/projects` returned HTTP `200`. |
| `test_live_cartesia_tts_connectivity` | PASS | Live `POST https://api.cartesia.ai/tts/bytes` synthesized PCM audio (`200`, non-empty). |
| `test_live_uuid_session_room_token_and_parsing` | PASS | LiveKit JWT room grant and UUID session parsing verified. |
| `test_live_gemini_llm_connectivity` (`gemini-3.5-flash-lite` via `AIClient` sync REST in bounded executor) | PASS | **7/7 live suite passed in `37.99s`** (fixed from `132,547 ms` `grpc_asyncio` hang). |
| **Live Gemini text probe** (`AIClient.generate_text`) | PASS | Returned `READY` (`tokens: 5`) in **`6,422.5 ms`**. |
| **Live Gemini structured Pydantic probe** (`AIClient.generate_structured`) | PASS | Returned `{'ready': True, 'word': 'READY'}` in **`1,649.7 ms`**. |
| **Live Gemini concurrent probe** (2 parallel `AIClient.generate_text` via `asyncio.gather`) | PASS | Returned `ONE`, `TWO` concurrently in **`6,754.6 ms`**. |
| **Direct Gemini REST probe** (`gemini-3.5-flash-lite` via `httpx.post`) | PASS | Returned HTTP `200 OK` (`OK_TEXT_RECEIVED`) in **`5,162.5 ms`** (cold `8,106.0 ms`). |

### Root Cause & Selected Fix
- **Exact SDK root cause:** In `langchain-google-genai 2.1.12`, `ChatGoogleGenerativeAI.async_client` explicitly rewrites `transport="rest"` back to `"grpc_asyncio"` (per upstream `googleapis/gapic-generator-python#1962`), causing `ainvoke()` to hang on affected environments. Also, cold module import (`from langchain_google_genai import ChatGoogleGenerativeAI`) ran inside `asyncio.wait_for(..., timeout=15.0)`, consuming ~10–13s of the per-request HTTP timeout on the first call.
- **Selected approach (Option A — zero new deps):** `google-genai` is not installed in `backend/.venv`. `LangChainLLMBackend` now invokes the synchronous REST client (`transport="rest"`, `max_retries=0`, `timeout=timeout_seconds`) inside a shared, bounded `ThreadPoolExecutor(max_workers=settings.AI_MAX_CONCURRENCY, thread_name_prefix="gemini-rest")` with a thread-safe `_cache_lock` around `_model_cache`. OpenAI continues using native async `ainvoke()`. The same bounded-executor REST pattern was applied in `backend/app/agents/graph.py` (`_voice_llm_executor`, `max_workers=2`).
- **Offline verification after fix:** `pytest -q` → **`75 passed, 7 deselected, 3 warnings in 101.23s`**; `ruff check main.py app tests` → **`All checks passed!`**; `compileall` → exit `0`; `git diff --check` → exit `0`.
- **Note on timeout threads:** `timeout=timeout_seconds` is passed directly to `model.invoke(...)` / `runnable.invoke(...)` so the underlying REST HTTP call actually times out and frees its worker thread even if the awaiting coroutine is cancelled.

## 2. Real Database Persistence, CRUD & Security Lifecycle

Verified via in-memory SQLite + real FastAPI ASGI stack (`AsyncClient`):
- `GET /api/health/ready`: **HTTP `200`**, `database: "ok"`, latency **`8.9 ms`**, `rss_mb: 103.0` (test import process; **`37.8 MB`** on live uvicorn dev server).
- Recruiter `POST /api/interviews/` (`question_count: 12`): **HTTP `201`**, persisted **12** questions, latency **`361.0 ms`**.
- `GET /api/interviews/` (canonical path, zero `307`): **HTTP `200`**.
- `PUT /api/interviews/{id}` → `GET /api/interviews/{id}`: persisted updates verified.
- Cross-recruiter isolation (`rec2` reading/deleting `rec1`'s interview): **HTTP `403`**.
- Candidate session creation (`POST /api/interviews/{id}/sessions`): **HTTP `201`**.
- LiveKit token creation (`POST /api/livekit/token`): **HTTP `200`** with token.
- Cross-candidate token theft attempt (`cand2` requesting token for `cand1`'s session): **HTTP `403`**.
- Candidate calling `GET /api/candidates/`: **HTTP `403`**.
- Cross-candidate report access (`GET /api/reports/{cand1}` as `cand2`): **HTTP `403`**.
- Owning recruiter `DELETE /api/interviews/{id}` → subsequent `GET`: **HTTP `204` → `404`**.
- All 7 recruiter dashboard endpoints (`/stats`, `/activity`, `/performance`, `/recent-interviews`, `/recent-candidates`, `/interview-candidates`, `/ranking`): **HTTP `200`**.

## 3. Performance & Memory Stability Measurements

| Metric | Value |
| --- | ---: |
| Live `uvicorn main:app` dev server `/api/health/ready` RSS | **37.8 MB** |
| FastAPI ASGI test process RSS after import | **100.0 MB** |
| LiveKit worker parent RSS (before lazy `graph.py`) | **208.6 MB** |
| LiveKit worker parent RSS (after lazy `graph.py`) | **156.3 MB** (-52.3 MB) |
| RSS before 10 sequential interview create+delete cycles | **105.2 MB** |
| RSS after 10 sequential interview create+delete cycles | **105.4 MB** (+0.2 MB, no leak) |
| `/api/health/ready` latency (ASGI) | **8.9 ms** |
| `POST /api/interviews/` (12 questions, ASGI) | **361.0 ms** |

## 4. Deep Not-Yet-Executed Live Paths
- Full WebRTC LiveKit room audio session (requires running LiveKit worker + browser mic + live room).
- Deepgram Aura TTS fallback live synthesis (primary Cartesia verified `200`).
- Silero VAD live audio frame stream test in production Linux container.
- Resume-to-job matching endpoint (NOT IMPLEMENTED — Sprint 2 backlog).
