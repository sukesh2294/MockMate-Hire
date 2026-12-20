# MockMate Hire 2.0 — Sprint 2 Implementation Plan (Phase 0)

**Status:** Planning Only (no modules implemented yet)  
**Date:** 2026-12-20  
**Goal:** Smallest safe, test-backed sequence to deliver the Sprint 2 AI Intelligence Engine without breaking existing flows, overwriting `graph.py`, or introducing microservices.

---

## 1. Pre-Flight Gate (Day 0 — Before Writing Any Sprint 2 Code)

1. **Live provider verification:** Run `backend\.venv\Scripts\python.exe -m pytest -m live -v` with real `backend/.env` credentials to confirm:
   - Exact valid `GEMINI_MODEL` ID (resolves question around `gemini-3.6-flash` in `graph.py` diff).
   - Exact valid Gemini embedding model ID (resolves `models/embedding-001` vs. `gemini-embedding-001`).
   - Deepgram STT API auth & Cartesia `sonic-3` byte synthesis.
2. **Owner sync on `backend/app/agents/graph.py`:** Review the existing unstaged diff (`26 insertions(+), 39 deletions(-)`) with the user and commit or branch it cleanly before refactoring.
3. **Database backup & Alembic stamp:** Back up `backend/MockMate.db` → `backend/MockMate.db.bak` and run `alembic stamp 0001_baseline`.
4. **Commit Sprint 1.1 untracks:** Ensure the 37 staged `git rm --cached` deletions stay untracked (never re-add `MockMate.db`, `storage/resumes/`, or `chroma_store/`).

---

## 2. Smallest Safe Implementation Sequence (6 Incremental Batches)

Each batch ships with offline unit/API tests, passes `ruff`, `pytest`, and leaves existing behavior working.

### Batch 1 — Reusable AI Client & Error Telemetry *(Days 1–2)*
- **Files to create:** `backend/app/ai/errors.py`, `backend/app/ai/telemetry.py`, `backend/app/ai/client.py`, `backend/app/ai/prompts/__init__.py`.
- **Files to update:** `backend/app/core/config.py` (add `LLM_TIMEOUT_SECONDS`, `VOICE_LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `EMBEDDING_MODEL`).
- **Dependencies:** Pre-flight live verification of `GEMINI_MODEL`.
- **Tests:** Mocked offline tests for structured Pydantic validation, 1 repair retry → `SchemaValidationError`, timeout → `TimeoutError`, 429 backoff → `RateLimitError`, missing creds → `AuthError`, telemetry redaction.
- **Acceptance:** Zero direct provider SDK calls needed in new services; zero silent heuristic fallbacks on failure.

### Batch 2 — Schema Migration `0002` + Resume Versioning *(Day 3)*
- **Files to create:** `backend/app/models/job.py`, `backend/app/models/resume_job_match.py`, `backend/app/models/answer_evaluation.py`, `backend/alembic/versions/0002_ai_intelligence_schema.py`.
- **Files to update:** `backend/app/models/{__init__,resume,interview,question,session,answer,report,practice}.py`, `backend/app/api/routes/candidates.py`, `backend/app/services/{interview_service,practice_service}.py` (query `is_latest == True`).
- **Dependencies:** `0001_baseline` stamped on `MockMate.db`.
- **Tests:** Fresh DB `alembic upgrade head`, copy-of-`MockMate.db` upgrade test (zero data loss), FK index checks, uploading 2 resumes preserves v1 and marks v2 `is_latest`.
- **Acceptance:** All existing Sprint 1 tests stay green plus new migration/versioning tests.

### Batch 3 — Resume Intelligence, Job Intelligence & Matching *(Days 4–6)*
- **Files to create:**
  - `backend/app/ai/prompts/{resume_v1,job_v1,match_v1}.py`
  - `backend/app/ai/resume_intelligence.py`, `backend/app/ai/job_intelligence.py`, `backend/app/ai/matching.py`
  - `backend/app/schemas/{job,match}.py` (extend `resume.py`)
  - `backend/app/api/routes/jobs.py` (register in `routes/__init__.py`)
- **Files to update:** `backend/app/services/resume_service.py` (keep security validation intact, call `ResumeIntelligence`), `backend/app/api/routes/candidates.py` (`GET /me/resumes`).
- **Dependencies:** Batches 1 & 2.
- **Tests:** Empty/scanned PDF (`422`), malformed PDF (`400`), prompt injection inside resume, quote-verification filter dropping hallucinated skills, missing/short JD (`422`), unsupported candidate claim flagged as `missing_evidence`, recruiter ownership isolation (`403`/`404`).
- **Acceptance:** Verified substring provenance on every extracted claim & match citation; no fabricated candidate experience.

### Batch 4 — Competency-Based Interview Planner + Practice Mode Gemini Fix *(Days 7–8)*
- **Files to create:** `backend/app/ai/prompts/planner_v1.py`, `backend/app/ai/interview_planner.py`.
- **Files to update:** `backend/app/services/interview_service.py`, `backend/app/api/routes/interviews.py` (add `plan/regenerate` and question edit endpoints), `backend/app/services/practice_service.py` (migrate off OpenAI-only path to `AIClient`, persist `generated_questions_json`, stop fabricating keywords & analytics), `backend/app/agents/agent.py` (load persisted practice questions from DB).
- **Dependencies:** Batches 1, 2, 3.
- **Tests:** Exact `question_count` (3–20), duration budget allocation, difficulty progression, JD+resume competency coverage, Practice Mode returns real Gemini structured evals (mocked) and honest `0`/empty analytics for new users, Practice agent loads persisted session questions.
- **Acceptance:** Recruiter reviews/edits AI-planned questions before sharing; Practice Mode no longer silently uses hardcoded fallbacks.

### Batch 5 — Answer Evaluator & Evidence-Based Report Generator *(Days 9–11)*
- **Files to create:** `backend/app/ai/prompts/{evaluator_v1,report_v1}.py`, `backend/app/ai/answer_evaluator.py`, `backend/app/ai/report_generator.py`.
- **Files to update:** `backend/app/services/candidate_service.py` (read persisted `scores_json`/`answer_evaluations` for new reports; keep legacy label for old rows), `backend/app/services/evaluation_service.py` (delegate or replace stub cleanly), `backend/app/api/routes/interviews.py` (`evaluate` + `transcript` endpoints), `backend/app/api/routes/reports.py`, `backend/app/schemas/report.py`.
- **Dependencies:** Batches 1 & 2.
- **Tests:** `temp=0` rubric schema consistency, hallucinated quote stripping & confidence downgrade, `insufficient_evidence` handling (never penalized as 0 without evidence), deterministic weighted score math, cross-recruiter & cross-candidate isolation, human-review disclaimer present.
- **Acceptance:** Zero arithmetic fake `+2 / 0 / -5` scores on new reports; every score cites verified transcript quotes.

### Batch 6 — Adaptive LangGraph Voice Engine & Session Lifecycle *(Days 12–14)*
- **Files to create:** `backend/app/ai/prompts/interviewer_v1.py`, `backend/app/ai/adaptive_engine.py`, `backend/tests/test_adaptive_engine.py`, `backend/tests/test_ai_evals_live.py` (`@pytest.mark.live` golden dataset ≥ 10 scenarios).
- **Files to update:** `backend/app/agents/agent.py` (lifecycle hooks: `active` on connect, turn transcript persistence with explicit `current_question_id`, `completed` + `ended_at` on end, enqueue/trigger `ReportGenerator`; optional non-blocking `asyncio.to_thread` Chroma RAG w/ graceful fallback when KB absent). Cut over from `graph.py` only after tests pass (preserving original `graph.py` diff history!).
- **Dependencies:** Batches 1, 2, 4, 5.
- **Tests:** Empty-content `AIMessage(tool_calls)` preservation, multipart content-block extraction (no raw Python repr to TTS), `max_followups_per_question` hard cap, explicit `question_id` linkage across follow-ups, provider failure apology + retry cap (2 failures → pause cleanly), interview completion status & report creation.
- **Acceptance:** Full offline adaptive graph suite green; optional live end-to-end voice session produces real `answers`, `answer_evaluations`, and `reports` rows with zero silent fallbacks.

---

## 3. Minimal Frontend Follow-Up (Keep Lean in Sprint 2)
Only touch UI where needed to surface Sprint 2 APIs (preserve existing design):
- `CreateInterviewPage.jsx`: optional Job/JD input + show generated competencies & expected evidence on Step 1.
- `ReportsPage.jsx`: display `evidence_coverage_ratio`, per-answer verified evidence quotes, `evaluation_confidence` / `insufficient_evidence` badges, and human-review disclaimer.
- `PracticeDashboardPage.jsx`: display explicit error toast if AI provider returns `502`/`503` (never pretend fallback succeeded).

---

## 4. Explicit Stop Conditions & Risks

| Condition | Action |
| --- | --- |
| Live `pytest -m live` fails on `GEMINI_MODEL` or `CARTESIA_MODEL` | Stop Batch 1 until valid model IDs are confirmed in `backend/.env` / `Settings`. |
| Any evaluation test detects demographic/accent/appearance cues in prompts | Block merge; remove non-job-relevant wording from prompt template. |
| Provider failure causes silent fake score | Block merge; ensure explicit error/status surfaces instead. |
| `alembic upgrade head` modifies/drops existing `MockMate.db` rows | Abort and restore `MockMate.db.bak`. |
| Voice turn latency > 3–4s due to rubric eval inside agent loop | Ensure rubric evaluation runs strictly **after** turn/session completion (async background), never inline before TTS. |

---

## 5. Sprint 2 Definition of Done
- All 6 batches merged with passing offline `pytest`, `ruff`, frontend `npm run lint`, and `npm run build`.
- Golden-dataset live eval (`pytest -m live`) executed manually against real Gemini/Deepgram/Cartesia and results documented honestly.
- Complete fairness audit of all `backend/app/ai/prompts/*.py` templates confirming strictly job-relevant evaluation criteria and human-in-the-loop authority.
- Ready for Sprint 3 ATS expansion (`organizations`, `organization_memberships`, `organization_invitations`, `candidates`, `applications`, `pipeline_stages`, `recruiter_feedback`).
