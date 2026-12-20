# MockMate Hire 2.0 — Sprint 2 Database & API Contracts (Phase 0 Plan)

**Status:** Design & Contract Specification Only (no migrations or routes changed in Phase 0)  
**Date:** 2026-12-20  
**Guiding rule:** Extend existing tables in place; add new tables **only** where no equivalent entity exists; keep `organization_id` nullable/additive now so Sprint 3+ ATS & `ORGANIZATION_INVITATION_DESIGN.md` integrate with zero rework.

---

## 1. Existing Table Audit (Zero Duplication Map)

All 10 existing tables live in `backend/app/models/` and are baselined by `backend/alembic/versions/0001_baseline_existing_tables.py`:

| Existing Table | Model File | Reuse Decision for Sprint 2 |
| --- | --- | --- |
| `users` | `models/user.py` | **Reuse as-is** for all authenticated Clerk identities. |
| `resume_data` | `models/resume.py` | **Extend in place** (drop `unique=True` on `candidate_id` to enable resume versioning + add structured profile columns). Do **not** create a duplicate `resumes` table. |
| `interviews` | `models/interview.py` | **Extend in place** with nullable `organization_id`, nullable `job_id`, `job_description` fallback (until `jobs` UI ships), `rubric_version`, `is_adaptive`, `max_followups_per_question`. |
| `questions` | `models/question.py` | **Extend in place** with `source`, `parent_question_id` (self-FK for adaptive follow-ups), `competency`, `expected_evidence_json`, `rubric_criteria_json`. |
| `interview_sessions` | `models/session.py` | **Extend in place** with `resume_id` (nullable FK → `resume_data.id`), `room_name`, `transcript_json`, `current_question_id`, `evaluation_status`, `completion_reason`. |
| `answers` | `models/answer.py` | **Extend in place** with `turn_index`, `is_followup`, `asked_question_text`, `transcript_start_ms`, `transcript_end_ms`. |
| `reports` | `models/report.py` | **Extend in place** with `scores_json`, `score_history_json`, `competency_breakdown_json`, `missing_evidence_json`, `human_review_prompts_json`, `evidence_coverage_ratio`, `rubric_version`, `model_name`, `prompt_version`, `status`. |
| `recordings` | `models/recording.py` | **Reuse as-is** (out of Sprint 2 scope). |
| `practice_sessions` | `models/practice.py` | **Extend in place** with `generated_questions_json` (fixes Practice LiveKit agent loading fallback questions!) and `evaluation_source`. |
| `practice_logs` | `models/practice.py` | **Extend in place** with `evaluation_source`, `model_name`, `prompt_version`, `evaluation_confidence`. |

---

## 2. Genuinely Missing Tables to Add in Sprint 2 (Alembic Revision `0002`)

Only **3 new tables** are needed for Sprint 2 AI Intelligence (strictly zero duplication):

### 2.1 `jobs` (Job Intelligence & Competency Framework anchor)
- `id` (PK, UUID str)
- `organization_id` (str, nullable, indexed — prepared for ATS `organizations.id` FK in Sprint 3)
- `created_by_user_id` (FK → `users.id`, indexed, not null)
- `title` (str, not null)
- `role` (str, not null)
- `experience_level` (str, not null)
- `description` (text, not null)
- `parsed_profile_json` (JSON, nullable — `JobProfileSchema`)
- `competency_framework_json` (JSON, nullable — weighted competencies + rubric anchors)
- `parse_status` (`"pending"` | `"completed"` | `"failed"`, default `"pending"`)
- `model_name`, `prompt_version` (nullable str)
- `created_at`, `updated_at` (TZ-aware timestamps)

### 2.2 `resume_job_matches` (Evidence-Backed Resume-to-Job Match)
- `id` (PK, UUID str)
- `organization_id` (str, nullable, indexed)
- `job_id` (FK → `jobs.id`, indexed, not null)
- `resume_id` (FK → `resume_data.id`, indexed, not null)
- `candidate_id` (FK → `users.id`, indexed, not null)
- `overall_alignment_band` (`"strong"` | `"moderate"` | `"partial"` | `"insufficient_evidence"`)
- `match_json` (JSON, not null — `MatchResultSchema`: matched/missing skills, relevance, verified evidence quotes, gaps)
- `status` (`"completed"` | `"failed"`)
- `model_name`, `prompt_version` (str)
- `created_at` (TZ-aware timestamp)
- Unique constraint: `(job_id, resume_id)`

### 2.3 `answer_evaluations` (Per-Answer Evidence-Based Rubric Evaluations)
- `id` (PK, UUID str)
- `answer_id` (FK → `answers.id`, unique, indexed, not null)
- `session_id` (FK → `interview_sessions.id`, indexed, not null)
- `question_id` (FK → `questions.id`, indexed, not null)
- `organization_id` (str, nullable, indexed)
- `rubric_version` (str, not null)
- `overall_status` (`"evaluated"` | `"insufficient_evidence"` | `"not_answered"` | `"evaluation_failed"`)
- `score` (float, nullable — `None` when `insufficient_evidence` or `evaluation_failed`)
- `dimensions_json` (JSON, not null — `technical_correctness`, `relevance`, `completeness`, `problem_solving_reasoning`, each w/ rubric level, rationale, verified quotes)
- `evidence_quotes_json` (JSON, not null — verified substrings only)
- `strengths_json`, `gaps_json`, `unsupported_claims_json` (JSON, not null)
- `evaluation_confidence` (`"high"` | `"medium"` | `"low"`)
- `confidence_reason` (str, nullable)
- `model_name`, `prompt_version` (str, not null)
- `latency_ms` (int, nullable)
- `created_at` (TZ-aware timestamp)

### Columns Added to Existing Tables (Additive, Safe for Existing SQLite Rows)
- **`resume_data`:** drop `UNIQUE` on `candidate_id` (via Alembic batch mode for SQLite); add `version` (int, default `1`), `is_latest` (bool, default `True`), `sha256` (str, nullable), `parsed_profile_json` (JSON, nullable), `parse_status` (str, default `"legacy"`), `model_name` (str, nullable), `prompt_version` (str, nullable).
- **`interviews`:** add `organization_id` (str, nullable, indexed), `job_id` (FK → `jobs.id`, nullable, indexed), `is_adaptive` (bool, default `False`), `max_followups_per_question` (int, default `2`), `rubric_version` (str, nullable), `plan_json` (JSON, nullable).
- **`questions`:** add `source` (str, default `"template"`), `parent_question_id` (FK → `questions.id`, nullable), `competency` (str, nullable), `expected_evidence_json` (JSON, nullable), `rubric_criteria_json` (JSON, nullable).
- **`interview_sessions`:** add `resume_id` (FK → `resume_data.id`, nullable), `room_name` (str, nullable), `transcript_json` (JSON, nullable), `current_question_id` (str, nullable), `evaluation_status` (str, default `"pending"`), `completion_reason` (str, nullable).
- **`answers`:** add `turn_index` (int, nullable), `is_followup` (bool, default `False`), `asked_question_text` (str, nullable), `transcript_start_ms` (int, nullable), `transcript_end_ms` (int, nullable).
- **`reports`:** add `scores_json` (JSON, nullable), `score_history_json` (JSON, nullable), `competency_breakdown_json` (JSON, nullable), `missing_evidence_json` (JSON, nullable), `human_review_prompts_json` (JSON, nullable), `evidence_coverage_ratio` (float, nullable), `rubric_version` (str, nullable), `model_name` (str, nullable), `prompt_version` (str, nullable), `status` (str, default `"legacy"`).
- **`practice_sessions`:** add `generated_questions_json` (JSON, nullable).
- **`practice_logs`:** add `evaluation_source` (str, default `"legacy"`), `model_name` (str, nullable), `prompt_version` (str, nullable), `evaluation_confidence` (str, nullable).

### Tenant Isolation Strategy (Forward-Compatible)
- All new and extended recruiter-owned rows include `organization_id` (nullable while single-recruiter ownership `recruiter_id`/`created_by_user_id` remains active).
- Every repository query accepts `owner_scope` (`recruiter_id`, and `organization_id` once `ORGANIZATION_INVITATION_DESIGN.md` tables ship in Sprint 3).
- Add FK indexes on all new and existing FK columns (`recruiter_id`, `interview_id`, `candidate_id`, `session_id`, `question_id`, `job_id`, `resume_id`, `organization_id`).

---

## 3. Pydantic & REST API Contracts

All endpoints live under `/api`, require Clerk JWT auth (`get_current_user`), enforce ownership/role checks, and return explicit error codes on AI provider failure (`502` schema failure, `503` provider unavailable, `429` rate limit — **never fake heuristic scores**).

### 3.1 Resume Intelligence (Extending `/api/candidates`)
- `POST /api/candidates/me/resume` *(existing — extended)*
  - Existing fields preserved (`candidate_name`, `skills`, `personalized_question`, `insight`, `uploaded_at`).
  - Added fields: `resume_id`, `version`, `parse_status`, `parsed_profile` (`ResumeProfileSchema` or `null`), `prompt_version`, `model_name`.
  - Empty/scanned PDF → HTTP `422` (`detail: "PDF contains no extractable text"`).
- `GET /api/candidates/me/resumes` *(new, candidate)* — lists candidate's versioned resumes (metadata only, no server filesystem path).

### 3.2 Job Intelligence (`/api/jobs` — new router, recruiter only)
- `POST /api/jobs` — creates job with `{ title, role, experience_level, description }`; parses JD via `JobIntelligence` into `parsed_profile` + `competency_framework`.
- `GET /api/jobs` — lists jobs scoped to recruiter (future: active org).
- `GET /api/jobs/{job_id}` — returns job + parsed competencies (`403`/`404` if not owner).
- `PUT /api/jobs/{job_id}` — updates JD and re-parses competencies if `description` changed.
- `POST /api/jobs/{job_id}/matches` — body `{ resume_id, candidate_id }`; computes & stores `ResumeJobMatch` (verifies recruiter owns job and candidate has consented/applied/interviewed).

### 3.3 Interview Planner (Extending `/api/interviews`)
- `POST /api/interviews` *(existing — backward-compatible)*
  - Optional new inputs: `job_id`, `resume_id` (if allowed), `is_adaptive: bool = False`, `max_followups_per_question: int = 2`.
  - When `job_id` is supplied, generates `question_count` (3–20) competency-mapped questions using `InterviewPlanner`. Without `job_id`, requires explicit `job_description` or explicit legacy flag (no silent fake questions on AI failure).
- `POST /api/interviews/{interview_id}/plan/regenerate` *(new, recruiter owner)* — regenerates draft question plan & rubric before candidate starts.
- `PATCH /api/interviews/{interview_id}/questions/{question_id}` *(new, recruiter owner)* — allows recruiter edit/review of generated questions.

### 3.4 Session Evaluation & Reports (Extending `/api/interviews` & `/api/reports`)
- `POST /api/interviews/{interview_id}/sessions/{session_id}/evaluate` *(new, recruiter owner or internal completion hook)* — runs `AnswerEvaluator` on persisted answers (idempotent per `answer_id` + `rubric_version`) then `ReportGenerator`. Returns `evaluation_status` (`"pending"|"running"|"completed"|"failed"`).
- `GET /api/interviews/{interview_id}/sessions/{session_id}/transcript` *(new, owner recruiter or owner candidate)* — returns ordered persisted turns & asked question mapping.
- `GET /api/reports/{candidate_id}` *(existing — backward-compatible)*
  - Keeps existing keys (`id`, `name`, `role`, `interviewDate`, `overall_score`, `recommendation`, `strengths`, `weaknesses`, `suggestions`, `scores`, `score_history`).
  - Adds optional fields: `status`, `evidence_coverage_ratio`, `competency_breakdown[]`, `answer_evaluations[]` (with verified quotes & confidence), `missing_evidence[]`, `human_review_prompts[]`, `disclaimer` (`"AI-generated decision support. Final hiring decisions require human review."`), `rubric_version`, `model_name`, `prompt_version`.
  - Stops synthesizing fake `+2 / 0 / -5` scores for new reports (legacy rows clearly marked `status: "legacy"`).

### 3.5 Practice Mode (Existing `/api/practice`, AI upgraded)
- `POST /api/practice/start` — persists `generated_questions_json` on `PracticeSession` so the LiveKit agent speaks the **same** questions shown on screen.
- `POST /api/practice/evaluate` — uses shared Gemini `AIClient` (not OpenAI-only); adds `evaluation_source` (`"llm"`), `model_name`, `prompt_version`, `evaluation_confidence`; returns explicit `503`/`502` on provider failure instead of fabricated keywords.
- `GET /api/practice/analytics` — returns honest `0` / empty lists when candidate has 0 completed sessions (no fabricated `65.0` readiness or fake `60.0` topic scores).

---

## 4. Compatibility & Migration Safety Rules
1. All new columns on existing tables are **nullable or have safe defaults** so existing rows in `backend/MockMate.db` remain valid.
2. SQLite requires Alembic `render_as_batch=True` (already configured in `backend/alembic/env.py`) to drop the `UNIQUE` constraint on `resume_data.candidate_id`.
3. `0001_baseline` must be stamped on `backend/MockMate.db` (after backup!) **before** applying revision `0002`.
4. Never drop or rename existing columns in Sprint 2.
5. Frontend existing consumers keep working because existing response keys remain intact while additive keys power richer UI.

---

## 5. Risks & Acceptance Criteria
- **Risk:** Dropping `UNIQUE` on `resume_data.candidate_id` changes queries expecting 1 row per candidate (`scalars().first()`). **Mitigation:** Update all existing `ResumeData` lookups in `interviews.py` and `practice_service.py` to filter `is_latest == True` (ordered by `created_at.desc()`).
- **Risk:** Large transcript/report payloads inflate list endpoints. **Mitigation:** Return full `answer_evaluations` only on detail endpoints, not recruiter dashboard lists.
- **Acceptance criteria:** `alembic upgrade head` passes on both empty DB and backed-up copy of `MockMate.db`; all API contracts verified with Pydantic round-trip & ownership tests; cross-user/cross-recruiter isolation tests return `403`/`404`.
