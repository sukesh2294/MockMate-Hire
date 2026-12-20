# MockMate Hire 2.0 — Sprint 2 Batch 1 Implementation Report
## Reusable AI Client Foundation

**Date:** 2026-12-20  
**Scope:** Batch 1 only (configuration, `AIError` taxonomy, telemetry, reusable `AIClient`, shared versioned prompt foundation, offline + bounded live tests). Zero DB schema changes, zero resume/ATS modules implemented, zero frontend changes, `backend/app/agents/graph.py` preserved untouched.

---

## 1. Files Created & Modified

### Created
- `backend/app/ai/errors.py` — Typed `AIError` taxonomy (`AIConfigurationError`, `AIAuthenticationError`, `AIRateLimitError`, `AIProviderUnavailableError`, `AITimeoutError`, `AIInvalidStructuredOutputError`, `AIUnsupportedModelError`, `AIContentSafetyError`, `AIUnexpectedProviderError`) + `classify_provider_error()` preserving original exception causes (`from exc`) without leaking secrets.
- `backend/app/ai/telemetry.py` — Metadata-only `AITelemetryEvent` dataclass (`to_safe_dict()` strict allowlist), `extract_token_usage()`, and `emit_telemetry()` (structured log + optional pluggable sink).
- `backend/app/ai/prompts/__init__.py` & `backend/app/ai/prompts/base.py` — Shared `PromptTemplate` contract (`prompt_id`, `version`, `purpose`, `input_contract`, `output_contract`, `safety_constraints`, `system_instruction`, `user_template`), `DEFAULT_SAFETY_CONSTRAINTS`, and `wrap_untrusted()` delimiter escaping. No module prompts added prematurely.
- `backend/app/ai/client.py` — Provider-independent `LLMBackend` protocol, `LangChainLLMBackend` adapter (verified `ChatGoogleGenerativeAI` + optional `ChatOpenAI`, always passing SDK `max_retries=0`), `AIClient` (`generate_text`, `generate_structured`), and `extract_text_content()`.
- `backend/tests/test_ai_client.py` — 11 deterministic offline unit tests.
- `docs/architecture/SPRINT_2_BATCH_1_IMPLEMENTATION_REPORT.md` (this report).

### Modified
- `backend/app/core/config.py` — Removed unsupported `gemini-2.0-flash` default (`GEMINI_MODEL: Optional[str] = None`); added separate `GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"`; added `LLM_TIMEOUT_SECONDS=30.0`, `VOICE_LLM_TIMEOUT_SECONDS=12.0`, `LLM_MAX_RETRIES=2`, `LLM_RETRY_BACKOFF_SECONDS=0.5`; updated `safe_summary()`.
- `backend/app/ai/providers.py` — Updated `resolve_llm_config()` to require non-blank `GEMINI_MODEL` when `LLM_PROVIDER == "gemini"` (zero silent substitution; STT/TTS factory unchanged and backward-compatible).
- `backend/.env.example` — Documented explicit `GEMINI_MODEL`, `GEMINI_EMBEDDING_MODEL`, timeout, and retry env vars (placeholders only).
- `backend/tests/conftest.py` — Added `GEMINI_MODEL=gemini-3.5-flash-lite` to isolated offline test env block only.
- `backend/tests/test_providers.py` — Updated Gemini assertions and added `test_llm_requires_gemini_model_when_gemini_selected`.
- `backend/tests/test_live_integration.py` — Replaced unbounded Gemini call with `AIClient(timeout_seconds=15.0, max_retries=0)` and added bounded `test_live_gemini_embedding_connectivity`.

### Deliberately Untouched
- `backend/app/agents/graph.py` — Pre-existing diff preserved verbatim (`git diff --stat`: `1 file changed, 26 insertions(+), 39 deletions(-)`).
- `backend/MockMate.db`, `backend/MockMate.backup_20261220_200749.db`, `backend/storage/resumes/*`, `backend/.env` — Untouched.
- `Frontend/` — Zero changes.

---

## 2. `AIClient` Design Summary

- **Provider-independent interface:** `AIClient` depends on `LLMBackend` protocol (`ainvoke_text`, `ainvoke_structured`), enabling deterministic offline mocks and future provider adapters without changing callers.
- **Deterministic timeouts & bounded retries:** Every call is wrapped in `asyncio.wait_for(..., timeout=timeout)`. `LangChainLLMBackend` passes `max_retries=0` to the SDK so `AIClient` has sole retry control. Only `retryable=True` errors (`AIRateLimitError`, `AIProviderUnavailableError`, `AITimeoutError`) retry with bounded exponential backoff + jitter. Non-retryable errors (`AIAuthenticationError`, `AIUnsupportedModelError`, `AIContentSafetyError`, `AIConfigurationError`) fail immediately.
- **Structured output validation:** Uses verified `ChatGoogleGenerativeAI.with_structured_output(schema_cls, include_raw=True)`. On `ValidationError` / invalid JSON, sends at most `repair_attempts` (default `1`) repair prompt naming required schema fields; raises `AIInvalidStructuredOutputError` if still invalid.
- **No silent heuristic fallback:** Failures always raise typed `AIError` subclasses.
- **Safe telemetry:** Logs structured JSON containing only `provider`, `model`, `operation`, `latency_ms`, `success`, token counts, `error_code`, `attempt`, and `prompt_version`. Never logs keys, prompts, resumes, answers, or PII.

---

## 3. Gemini Model Diagnostic Benchmark (No Silent Substitution)

Run against the credentials in `backend/.env` with `timeout=15, max_retries=0`:

| Model ID | Result | Latency | Exact Finding |
| --- | --- | --- | --- |
| `gemini-2.0-flash` *(removed default)* | Unsupported (`ListModels = False`) | — | Removed from `config.py`. |
| `gemini-2.5-flash` | **FAIL** (`NotFound 404`) | `1,093 ms` | Google states: *"no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite."* |
| `gemini-2.5-flash-lite` | **FAIL** (`NotFound 404`) | `813 ms` | Same deprecation message pointing to `models/gemini-3.5-flash-lite`. |
| `gemini-3.5-flash` *(current `backend/.env`)* | **FAIL** (`DeadlineExceeded 504`) | `14,469 ms` | Listed as supported, timed out at 15s. |
| `gemini-3.6-flash` *(`graph.py` fallback)* | **FAIL** (`DeadlineExceeded 504`) | `14,515 ms` | Listed as supported, timed out at 15s. |
| **`gemini-3.5-flash-lite`** *(Google-recommended)* | **PASS** (`text='READY'`) | **`2,172 ms`** | Returned `usage={'input_tokens': 8, 'output_tokens': 1, 'total_tokens': 9}`. |
| `gemini-3.6-flash-lite` | **FAIL** (`NotFound 404`) | `1,047 ms` | Not found for `generateContent`. |
| `gemini-embedding-001` | **PASS** (`dim=3072`) | < 5s | Set as separate `GEMINI_EMBEDDING_MODEL`. |
| `models/embedding-001` *(`graph.py` diff)* | **FAIL** (`NotFound 404`) | — | Not modified in Batch 1 per scope. |

> **Action for owner:** `backend/.env` was **not** modified automatically. Update `GEMINI_MODEL=gemini-3.5-flash-lite` manually in `backend/.env` (and re-run `pytest -m live -v`) if you approve switching off the timing-out `gemini-3.5-flash`.

---

## 4. Verification Results (Final — With `GEMINI_MODEL=gemini-3.5-flash-lite`)

### Live Provider Suite (`pytest -m live -v`, Bounded 15s, No Substitution)
- Total duration: **`14.57s`** — **`7 passed, 36 deselected, 2 warnings`** (exit `0`).
  - `test_live_provider_configuration_summary`: **PASS**
  - `test_live_gemini_llm_connectivity` (`gemini-3.5-flash-lite`, `timeout_seconds=15.0, max_retries=0`): **PASS**
  - `test_live_gemini_embedding_connectivity` (`gemini-embedding-001`, unchanged): **PASS**
  - `test_live_deepgram_stt_connectivity`: **PASS**
  - `test_live_cartesia_tts_connectivity` (`sonic-3`): **PASS**
  - `test_live_uuid_session_room_token_and_parsing`: **PASS**
  - `test_live_provider_config_presence_only`: **PASS**
- Provider factory check: `LLM_PROVIDER: gemini | LLM_MODEL: gemini-3.5-flash-lite | EMBEDDING_MODEL: gemini-embedding-001`.
- Warnings: 2 `FutureWarning` messages from `google.api_core` / `google.ai.generativelanguage_v1beta` regarding Python `3.11.9` EOL (`2027-10-24`).

### Offline Regression Checks
- `backend\.venv\Scripts\python.exe -m pytest -v` → **`36 passed, 7 deselected in 1.30s`** (exit `0`).
- `backend\.venv\Scripts\ruff.exe check main.py app tests` → **`All checks passed!`** (exit `0`).
- `backend\.venv\Scripts\python.exe -m compileall -q main.py app` → exit `0`.
- `git diff --check` → exit `2` (one pre-existing trailing blank line at `.gitignore:38`; zero whitespace issues in any Python or frontend file).
- Preserved data & scope: `backend/app/agents/graph.py` unchanged (`26 insertions(+), 39 deletions(-)`), `backend/MockMate.db` exists, `backend/MockMate.backup_20261220_200749.db` exists, all `23` local resumes intact, `0` sensitive/generated paths tracked.

---

## 5. Remaining Limitations & Recommended Batch 2 Starting Point

### Limitations
1. Existing services (`practice_service.py`, `resume_service.py`, `interview_service.py`, `evaluation_service.py`) are not yet wired to `AIClient` (intentional — scheduled for Batches 3–5).
2. Supabase PostgreSQL URL is still not configured in this workspace; `backend/MockMate.db` is unstamped.
3. `graph.py` still uses `models/embedding-001` (`404`) and preserves its pre-existing unstaged diff (scheduled for Batch 6 coordination).
4. Python `3.11.9` reaches Google library EOL on `2027-10-24` (`FutureWarning` emitted during live tests).
5. End-to-end LiveKit WebRTC voice session (worker + browser audio + transcript persistence) is not yet verified (scheduled for Batch 6).

### Recommended Batch 2 Starting Point
1. Stamp `0001_baseline` on local `backend/MockMate.db` (backup `MockMate.backup_20261220_200749.db` already verified).
2. Execute **Sprint 2 Batch 2**: additive Alembic migration `0002_ai_intelligence_schema.py` adding `jobs`, `resume_job_matches`, `answer_evaluations`, resume versioning on `resume_data`, and metadata columns on existing tables (tested against fresh DB + backup copy of `MockMate.db`).
