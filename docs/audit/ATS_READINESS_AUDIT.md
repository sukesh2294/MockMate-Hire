# MockMate Hire 2.0 — ATS Readiness Audit (Phase 0)

**Audit date:** 2026-12-20  
**Mode:** Read-only repository audit  
**Scope:** Existing database schema (SQLAlchemy models + `MockMate.db` + `0001_initial.sql`), entity gap analysis for ATS capabilities, schema limitations, and incremental migration plan without duplicate tables.

---

## 1. Executive Summary

The existing database contains **10 tables** (verified in `backend/app/models/` and live read-only inspection of `backend/MockMate.db`). Those tables map well to **single-recruiter AI screening interviews** and **candidate practice mode**, but **cannot yet support multi-tenant ATS workflows** (organizations, jobs, applications, pipeline stages, scheduling, recruiter feedback, or evidence-based answer evaluations).

**Zero duplicate tables should be created.** Existing entities (`users`, `interviews`, `interview_sessions`, `questions`, `answers`, `reports`, `resume_data`, `recordings`, `practice_sessions`, `practice_logs`) should be **extended in place** with nullable/backfilled foreign keys and new complementary ATS tables added strictly where no equivalent entity exists.

---

## 2. Verified Current Database State (`backend/MockMate.db`)

| Table | SQLAlchemy Model | Rows | Primary Key | Foreign Keys | Secondary Indexes | In `0001_initial.sql`? |
| --- | --- | --- | --- | --- | --- | --- |
| `users` | `User` (`models/user.py`) | 2 | `id` (str UUID) | None | None (autoindexes for PK, `clerk_id`, `email`) | Yes |
| `interviews` | `Interview` (`models/interview.py`) | 2 | `id` (legacy `int-*`) | `recruiter_id → users.id` | None | Yes |
| `questions` | `Question` (`models/question.py`) | 8 | `id` (str UUID) | `interview_id → interviews.id` | None | Yes |
| `interview_sessions` | `InterviewSession` (`models/session.py`) | 24 (all `pending`) | `id` (str UUID) | `interview_id → interviews.id`, `candidate_id → users.id` | None | Yes |
| `answers` | `Answer` (`models/answer.py`) | 5 | `id` (str UUID) | `session_id → interview_sessions.id`, `question_id → questions.id`, `candidate_id → users.id` | None | Yes |
| `reports` | `Report` (`models/report.py`) | 0 | `id` (str UUID) | `session_id → interview_sessions.id` (unique), `candidate_id → users.id` | None (autoindex for unique `session_id`) | Yes |
| `resume_data` | `ResumeData` (`models/resume.py`) | 2 | `id` (str UUID) | `candidate_id → users.id` (unique) | None (autoindex for unique `candidate_id`) | Yes |
| `recordings` | `Recording` (`models/recording.py`) | 0 | `id` (str UUID) | `session_id → interview_sessions.id` | None | Yes |
| `practice_sessions` | `PracticeSession` (`models/practice.py`) | 9 | `id` (str UUID) | `candidate_id → users.id` | None | **No** |
| `practice_logs` | `PracticeLog` (`models/practice.py`) | 19 | `id` (str UUID) | `session_id → practice_sessions.id` | None | **No** |

### SQL vs. ORM Drift (Verified)
- `0001_initial.sql` specifies `ON DELETE CASCADE` on all foreign keys and PostgreSQL-specific `TIMESTAMPTZ` / `JSONB` / `NOW()`.
- SQLAlchemy models **omit `ondelete="CASCADE"`** on `ForeignKey(...)`, relying solely on ORM `cascade="all, delete-orphan"`.
- `practice_sessions` and `practice_logs` exist in ORM and `MockMate.db` (via `Base.metadata.create_all`) but are **missing from `0001_initial.sql`**.
- `Interview.updated_at` uses naive `datetime.utcnow` inside a `DateTime(timezone=True)` column.
- **Zero secondary indexes** exist on any FK or filter column (`recruiter_id`, `interview_id`, `candidate_id`, `session_id`, `question_id`, `status`).

---

## 3. ATS Entity Mapping (Existing vs. Missing)

| Required 2.0 Entity | Equivalent Existing Table? | Fit Assessment | Strategy (Avoid Duplicates) |
| --- | --- | --- | --- |
| **Organizations** | **None** | Completely missing. Everything is owned directly by a single `recruiter_id`. | Add `organizations` + `organization_memberships` (links `users` to orgs with role: `owner`, `admin`, `recruiter`, `interviewer`, `viewer`). |
| **Jobs** | Partially in `interviews` (`title`, `role`, `experience_level`) | **Insufficient:** `interviews` conflates a *job posting* (JD, department, location, status, salary/skills, hiring team) with an *interview template/round* (duration, question set, rubric). One job needs multiple interview rounds. | Add `jobs` table (`organization_id`, `title`, `description`, `requirements_json`, `experience_level`, `status`, `created_by`). Link existing `interviews.job_id` (nullable initially) so `interviews` becomes the interview round/template. |
| **Candidates** | Partially in `users` (`role="candidate"`) | **Partially sufficient:** works for self-registered Clerk candidates, but **insufficient** for ATS recruiters adding/importing candidates who haven't signed up yet, or storing recruiter-scoped metadata (phone, LinkedIn, source, tags, org isolation). | Add `candidates` (or `candidate_profiles`) table scoped by `organization_id` with nullable `user_id → users.id` (for Clerk-linked login). Keep `users` strictly for authenticated identities. |
| **Applications** | **None** | Completely missing. `interview_sessions` links a candidate straight to an interview with no job application, source, resume snapshot, or pipeline stage. | Add `applications` (`organization_id`, `job_id`, `candidate_id`, `resume_id`, `stage_id`, `status`, `applied_at`). Add nullable `application_id` FK on `interview_sessions`. |
| **Hiring Pipeline / Stages** | **None** | Completely missing. Currently only `Report.recommendation` (`recommended`/`review`/`needs_improvement`) exists. | Add `pipeline_stages` (per job or org default) + `application_stage_events` (immutable audit trail of stage moves with `moved_by`, timestamp, reason). |
| **Interviews (Templates / Rounds)** | **`interviews` (exists)** | **Reusable** once decoupled from job postings. Needs `organization_id`, `job_id` (nullable), `rubric_id`/`rubric_json`, `is_adaptive`, `difficulty_policy`, and `created_by` (keep `recruiter_id` during transition). | **Extend `interviews` in place** (do not duplicate). |
| **Interview Sessions** | **`interview_sessions` (exists)** | **Reusable**. Needs `application_id` (nullable), `scheduled_start`/`scheduled_end` (or linked schedule record), `room_name`, `transcript_json` (or `transcript_turns` table), `resume_snapshot_id`, and `evaluation_status`. | **Extend `interview_sessions` in place** (do not duplicate). |
| **Interview Scheduling** | **None** | Currently only `CandidatePortalPage` self-serve links exist; no scheduled slots, invitations, expiry tokens, timezone, or reschedule status. | Add `interview_invitations` (token hash, expiry, status, sent_at, scheduled_at, timezone, calendar metadata) referencing `interview_sessions` / `applications`. |
| **Questions** | **`questions` (exists)** | **Reusable**. Needs `source` (`template`/`jd`/`resume`/`adaptive_followup`), `parent_question_id` (self-FK for follow-ups), `competency`, `expected_evidence_json`. | **Extend `questions` in place** (do not duplicate). |
| **Answers** | **`answers` (exists)** | **Reusable**. Needs `transcript_start_ms`/`end_ms`, `is_followup`, `asked_question_text` (exact text asked), `turn_index`. | **Extend `answers` in place** (do not duplicate). |
| **Evaluations (Per-Answer Rubric)** | Only `practice_logs` (for practice mode) and unused `analysis_service.py` | **Insufficient:** `reports` stores one session-level score with no per-answer rubric, evidence quotes, model version, or prompt version. | Add `answer_evaluations` (`answer_id`, `rubric_version`, `score`, `dimensions_json`, `evidence_quotes_json`, `strengths_json`, `gaps_json`, `model_name`, `prompt_version`, `evaluation_source`). Keep `practice_logs` strictly for self-practice. |
| **Reports** | **`reports` (exists)** | **Reusable** for AI summary reports. Needs `scores_json` (real technical/communication/confidence breakdown — currently fabricated in `candidate_service.py`), `score_history_json`, `rubric_version`, `model_name`, `prompt_version`, `status`. | **Extend `reports` in place** (do not duplicate). Drop hardcoded synthesis in `candidate_service.py`. |
| **Recruiter Feedback & Notes** | **None** | Completely missing. Recruiters cannot leave human overrides, scorecards, comments, or hiring decisions separate from AI output. | Add `recruiter_feedback` (`application_id`, `session_id` nullable, `author_id → users.id`, `rating`, `decision`, `notes`, `created_at`). |
| **Resumes (Versioned)** | **`resume_data` (exists)** | **Insufficient:** `candidate_id` has a **UNIQUE constraint**, so uploading a new resume overwrites the previous resume used in earlier interviews! | Drop unique constraint on `candidate_id` (or evolve to `resumes` table with `is_latest`, `parsed_profile_json`, `sha256`, `storage_key`) so each `application` / `interview_session` pins its exact resume snapshot. |
| **Recordings** | **`recordings` (exists)** | Reusable schema (currently 0 rows). Add `recording_type` (`audio`/`video`/`screen`), `duration_seconds`, `retention_expires_at`, `storage_provider`. | **Extend `recordings` in place**. |

---

## 4. Detailed ATS Readiness Findings

### ATS-01: Zero Multi-Tenant / Organization Isolation in Schema or Queries
- **File paths:** `backend/app/models/user.py`, `backend/app/models/interview.py`, `backend/app/services/candidate_service.py`, `backend/app/api/routes/reports.py`
- **Relevant classes/functions:** `User`, `Interview`, `list_candidates`, `read_candidate_report`
- **Current implementation:** No `organization_id` column anywhere. Recruiters own interviews via `recruiter_id`, while `list_candidates` and `read_candidate_report` query globally across **all** candidates/reports in the DB.
- **Problem or limitation:** Two recruiters from different companies cannot safely share the platform; team-based hiring within one company is impossible.
- **Severity:** **Critical**
- **Recommended change:** Introduce `organizations` and `organization_memberships`; add `organization_id` to `interviews`, `jobs`, `candidates`, `applications`; enforce org-scoped query filtering in a repository/service layer and require `org_id` context on every recruiter endpoint.
- **Dependencies:** `SEC-01`, `SEC-02`, `ARCH-10` (Alembic).
- **Test required:** Multi-tenant isolation test suite verifying Recruiter A (Org 1) gets 403/404 when reading Org 2 jobs, interviews, candidates, applications, sessions, reports, or RAG chunks.

### ATS-02: Missing Core ATS Entities (Jobs, Applications, Pipeline Stages, Invitations, Feedback)
- **File paths:** `backend/app/models/__init__.py`, `backend/app/models/interview.py`, `backend/app/models/session.py`
- **Current implementation:** Only `interviews` and `interview_sessions` exist. No job description storage, no candidate applications, no hiring stage workflow, no scheduling/invite tokens, no recruiter notes/decisions.
- **Problem or limitation:** Cannot support an ATS pipeline or JD-aware AI question generation (Phase 1 AI priority also depends on structured JD data!).
- **Severity:** **High**
- **Recommended change:** Add `jobs`, `candidates`, `applications`, `pipeline_stages`, `application_stage_events`, `interview_invitations`, and `recruiter_feedback` via Alembic migrations in phased order (start with `organizations` + `jobs` + `applications` so AI engine can consume real JDs immediately).
- **Dependencies:** `ARCH-10` (Alembic).
- **Test required:** Schema migration + FK/cascade + CRUD API tests for each new entity.

### ATS-03: `ResumeData.candidate_id` Unique Constraint Prevents Resume Versioning
- **File path:** `backend/app/models/resume.py` (line 10), `backend/app/api/routes/candidates.py` (lines 35–49)
- **Relevant class/function:** `ResumeData`, `upload_resume`
- **Current implementation:** `candidate_id` is `unique=True`; re-uploading mutates the single row in place.
- **Problem or limitation:** Destroys historical resume evidence tied to past interviews/applications and prevents a candidate from tailoring resumes per job application.
- **Severity:** **High**
- **Recommended change:** Remove `unique=True`, add `version`/`is_latest`/`sha256`/`parsed_profile_json`/`storage_key`, and reference `resume_id` from `applications` and `interview_sessions`.
- **Dependencies:** `ARCH-10`, `SEC-05` (safe upload handling).
- **Test required:** Test uploading two resumes preserves both records, marks only newest `is_latest=True`, and prior session stays linked to v1.

### ATS-04: `Report` Schema Lacks Real Breakdown Storage & Per-Answer Evidence
- **File path:** `backend/app/models/report.py`, `backend/app/services/candidate_service.py` (lines 85–95)
- **Relevant class/function:** `Report`, `get_candidate_report`
- **Current implementation:** Stores only `overall_score`, `recommendation`, `strengths`, `weaknesses`, `suggestions`. `candidate_service.py` fabricates `scores` (`overall_score + 2`, `overall_score`, `overall_score - 5`) and `score_history` (`Q1`/`Q2`/`Q3`).
- **Problem or limitation:** Zero auditability or evidence linking scores to actual candidate answers; cannot satisfy explainable AI hiring evaluation standards.
- **Severity:** **High**
- **Recommended change:** Add `answer_evaluations` table for per-answer evidence & rubric scores; add `scores_json`, `score_history_json`, `rubric_version`, `model_name`, `prompt_version`, `status` to `reports`.
- **Dependencies:** `AI-09`, `ARCH-03`.
- **Test required:** Integration test proving report breakdown matches aggregated `answer_evaluations` rows rather than arithmetic offsets.

### ATS-05: Missing Foreign-Key Indexes & Cascade Parity
- **File paths:** `backend/app/models/*.py`, `backend/migrations/0001_initial.sql`
- **Current implementation:** Verified in `MockMate.db`: zero secondary indexes exist on any FK column or status column. SQLAlchemy FKs lack `ondelete="CASCADE"` even though `0001_initial.sql` defines it.
- **Problem or limitation:** Full table scans on recruiter dashboards, candidate lookups, and session answer fetches as data grows; inconsistent delete behavior between raw SQL and ORM migrations on PostgreSQL. Also SQLite requires `PRAGMA foreign_keys=ON` per connection to enforce FKs!
- **Severity:** **Medium**
- **Recommended change:** Add `index=True` on all FK and common filter columns (`recruiter_id`, `organization_id`, `interview_id`, `job_id`, `candidate_id`, `session_id`, `question_id`, `status`), align `ondelete` clauses, and enable `PRAGMA foreign_keys=ON` for SQLite connections in `app/db/session.py`.
- **Dependencies:** `ARCH-10`.
- **Test required:** Migration verification checking indexes exist + SQLite FK enforcement test.

### ATS-06: No Recruiter Invitation / Magic-Link Access or Candidate Role Separation
- **File paths:** `Frontend/src/pages/recruiter/CreateInterviewPage.jsx`, `Frontend/src/pages/candidate/CandidatePortalPage.jsx`, `backend/app/api/routes/interviews.py`
- **Current implementation:** Share link is simply `/candidate/{interview.id}` (raw interview ID). No invite token, expiration, single-use enforcement, or candidate binding.
- **Problem or limitation:** Anyone with an interview UUID can start unlimited sessions; cannot schedule time windows or prevent unauthorized attempts.
- **Severity:** **High**
- **Recommended change:** Generate signed/hashed `interview_invitations` tokens bound to `(application_id, candidate_id, interview_id)` with `expires_at`, `max_attempts`, and `status`.
- **Dependencies:** `ATS-02`, `SEC-03`.
- **Test required:** Verify expired, revoked, or wrong-candidate invitation tokens are rejected with 403/410.

### ATS-07: Missing `Interview.description` / `requirements` & `Question` Metadata
- **File paths:** `backend/app/models/interview.py`, `backend/app/models/question.py`, `backend/app/schemas/interview.py`
- **Current implementation:** `Interview` only has `title`, `role`, `experience_level`, `duration_minutes`, `status`. `Question` only has `text`, `type`, `difficulty`, `position`.
- **Problem or limitation:** Even without full ATS UI, AI question generation cannot be JD-aware or track adaptive follow-ups until JD fields and `source`/`parent_question_id`/`competency` columns exist.
- **Severity:** **High**
- **Recommended change:** Add `jobs` (with `description`, `requirements_json`) and link `interviews.job_id`, plus add `source`, `parent_question_id`, `competency`, `expected_evidence_json` to `questions`.
- **Dependencies:** `ARCH-10`.
- **Test required:** API test creating a job + interview with JD-linked questions and storing a follow-up question referencing `parent_question_id`.

---

## 5. Recommended Schema Evolution Order (Incremental, Zero Duplication)

1. **Baseline Alembic migration** capturing the exact 10 existing tables + FK indexes + `PRAGMA foreign_keys=ON` for SQLite.
2. **Tenant & JD Foundation (enables AI + Security):** `organizations`, `organization_memberships`, `jobs` (nullable `organization_id`/`job_id` added to `interviews`).
3. **Evidence-Based AI Foundation:** `resumes` versioning (drop unique constraint on `resume_data.candidate_id`), extend `questions`/`answers`/`reports`, add `answer_evaluations`.
4. **Full ATS Pipeline:** `candidates` (org-scoped, nullable `user_id`), `applications`, `pipeline_stages`, `application_stage_events`, `interview_invitations`, `recruiter_feedback`.
5. **Backfill & Tighten:** Backfill existing rows into a default org, make `organization_id` `NOT NULL` where applicable, drop legacy nullable fallbacks.
