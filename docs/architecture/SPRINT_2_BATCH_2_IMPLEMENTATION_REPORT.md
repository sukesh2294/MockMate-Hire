# MockMate Hire 2.0 — Sprint 2 Batch 2 Implementation Report
## Additive Database Migration & Resume Versioning

**Date:** 2026-12-20  
**Scope:** Batch 2 only (`resume_versions` table, Alembic migration `0002_resume_versioning`, backward-compatible ORM/schemas/services/endpoints, disposable-DB tests). Zero Job Intelligence, Matching, Planner, Evaluator, LangGraph, or Frontend changes. Real `backend/MockMate.db` untouched (neither stamped nor migrated). Zero Supabase operations.

---

## 1. Before / After Schema

### Before (`0001_baseline` + Actual `backend/MockMate.db`)
- Only `resume_data` existed (`id`, `candidate_id UNIQUE FK -> users.id`, `file_name`, `text`, `skills JSON`, `personalized_question`, `created_at`).
- Actual `MockMate.db` had **2 rows** in `users`, **2 rows** in `resume_data`, **0** secondary indexes on `resume_data`, and **no** `alembic_version` table.
- Re-uploading overwrote the single `resume_data` row in place, destroying history.

### After (`0002_resume_versioning` — Additive)
- **`resume_data`:** **Completely untouched** — keeps its existing `UNIQUE(candidate_id)` constraint, rows, and FK, acting as a synchronized legacy active-resume projection.
- **`resume_versions` (new table):**
  - `id` (`VARCHAR`, PK, UUID)
  - `candidate_id` (`VARCHAR`, FK → `users.id ON DELETE CASCADE`, `NOT NULL`)
  - `version_number` (`INTEGER`, `NOT NULL`)
  - `is_active` (`BOOLEAN`, `NOT NULL`, server default `true`)
  - `original_filename` (`VARCHAR`, `NOT NULL` — sanitized basename for display)
  - `storage_filename` (`VARCHAR`, `NOT NULL` — server-generated UUID filename)
  - `storage_path` (`VARCHAR`, `NOT NULL` — relative object key, e.g. `resumes/<uuid>.pdf`; no raw PDF blobs stored in DB)
  - `storage_provider` (`VARCHAR`, `NOT NULL`, server default `'local'` — ready for future private object storage)
  - `mime_type` (`VARCHAR`, `NOT NULL`, server default `'application/pdf'`)
  - `file_size_bytes` (`INTEGER`, `NOT NULL`, server default `'0'`)
  - `sha256` (`VARCHAR`, nullable)
  - `extracted_text` (`VARCHAR`, `NOT NULL`, server default `''`)
  - `skills` (`JSON`, `NOT NULL`)
  - `personalized_question` (`VARCHAR`, nullable)
  - `processing_status` (`VARCHAR`, `NOT NULL`, server default `'completed'`)
  - `uploaded_at` (`TIMESTAMPTZ` / `DATETIME`, `NOT NULL`, server default `now()`)

### Constraints & Indexes Added on `resume_versions`
- `uq_resume_versions_candidate_version`: `UNIQUE (candidate_id, version_number)`
- `ck_resume_versions_version_positive`: `CHECK (version_number >= 1)`
- `ck_resume_versions_size_nonnegative`: `CHECK (file_size_bytes >= 0)`
- `ix_resume_versions_candidate_id`: index on `(candidate_id)`
- `ix_resume_versions_candidate_uploaded`: composite index on `(candidate_id, uploaded_at)`
- **`uq_resume_versions_active_candidate` (partial unique index):**
  - PostgreSQL: `WHERE is_active IS TRUE`
  - SQLite: `WHERE is_active = 1`
  - Guarantees **at most one active resume version per candidate** at the database engine level.

---

## 2. Migration Design & Backfill Strategy

- **Why a new table instead of recreating `resume_data`:** Avoids destructive SQLite copy/drop/rename table recreation, preserves existing `UNIQUE(candidate_id)` guarantees and `User.resume` relationship, and supports immutable history + future object storage cleanly.
- **Backfill (`_backfill_from_resume_data`):** Idempotently reads existing rows from `resume_data` and inserts `version_number = 1`, `is_active = True`, `storage_provider = 'local'`, `storage_path = f'resumes/{file_name}'`, `processing_status = 'completed'`, preserving `skills`, `text`, `personalized_question`, and `created_at` (skips any candidate already having a `resume_versions` row).
- **Offline `--sql` safety:** `_table_exists()` and `_backfill_from_resume_data()` detect `context.is_offline_mode()` so `alembic upgrade --sql` generates clean static DDL without invoking `sa.inspect()` on a `MockConnection`.
- **Downgrade:** `alembic downgrade 0001_baseline` drops `resume_versions` and its indexes while leaving `resume_data` completely intact.

---

## 3. Files Created & Modified

### Created
- `backend/alembic/versions/0002_resume_versioning.py`
- `backend/tests/test_resume_versioning.py`
- `docs/architecture/SPRINT_2_BATCH_2_IMPLEMENTATION_REPORT.md`

### Modified
- `backend/app/models/resume.py` — Added `ResumeVersion` alongside preserved `ResumeData`.
- `backend/app/models/user.py` — Added `User.resume_versions` relationship (kept `User.resume`).
- `backend/app/models/__init__.py` — Exported `ResumeVersion`.
- `backend/app/schemas/resume.py` — Added optional versioning fields on `ResumeAnalysisResponse`, plus `ResumeVersionRead` (omits internal `storage_path`) and `ResumeVersionListResponse`.
- `backend/app/services/resume_service.py` — Added additive metadata to `analyze_resume()`, plus transactional `create_resume_version()`, `list_resume_versions()`, `get_resume_version_by_id()`, `get_active_resume_version()`, `set_active_resume_version()`, and backward-compatible `get_active_resume_skills_and_text()`.
- `backend/app/api/routes/candidates.py` — Wired `POST /me/resume` to versioned creation; added ownership-scoped `GET /me/resumes`, `GET /me/resumes/{version_id}`, and `PUT /me/resumes/{version_id}/activate`.
- `backend/app/api/routes/interviews.py` — Reads active resume skills via `get_active_resume_skills_and_text`.
- `backend/app/services/practice_service.py` — Reads active resume skills/text via `get_active_resume_skills_and_text`.

### Untouched
- `backend/app/agents/graph.py` (`26 insertions(+), 39 deletions(-)` preserved verbatim).
- `backend/MockMate.db` (verified tables unchanged, neither stamped nor migrated).
- `backend/MockMate.backup_20261220_200749.db` and all `23` local PDFs in `backend/storage/resumes/`.
- `Frontend/` (zero changes).

---

## 4. Verification Results

| Check | Exact Result |
| --- | --- |
| Offline `pytest` | **`41 passed, 7 deselected`** (exit `0`) — includes all 5 new tests in `test_resume_versioning.py` (fresh migration upgrade/downgrade/re-upgrade, baseline backfill + FK + unique + partial-unique + check constraints, multiple versions + active switch + legacy sync, legacy fallback without version row, API ownership isolation & upload regression) |
| Disposable copy of `MockMate.backup_20261220_200749.db` | **`PASS`** (`integrity=ok`, `resume_data=2`, `resume_versions=2`, `active=2`) |
| Offline PostgreSQL DDL (`alembic upgrade 0001_baseline:0002_resume_versioning --sql`) | **Exit `0`** — generated valid PostgreSQL DDL including `ON DELETE CASCADE`, `CHECK`, `UNIQUE`, and `WHERE is_active IS TRUE` partial unique index |
| `ruff check main.py app tests` | **`All checks passed!`** (exit `0`) |
| `python -m compileall -q main.py app` | Exit `0` |
| `git diff --check` | Exit `2` — same single pre-existing trailing blank line at `.gitignore:38` (zero Python whitespace errors) |
| Real `backend/MockMate.db` safety check | Verified: `resume_versions` and `alembic_version` NOT present |

---

## 5. SQLite & PostgreSQL Compatibility + Remaining Work

- **SQLite:** Verified live end-to-end (fresh DB, seeded baseline backfill, copy of real backup, FK enforcement, partial unique index, downgrade, re-upgrade).
- **PostgreSQL:** Local `psql.exe` is installed and `:5432` accepted connections, **but** no isolated test Postgres credentials were supplied and Supabase was intentionally untouched. Offline PostgreSQL DDL compilation **passed** (`exit 0`); live PostgreSQL/Supabase runtime migration verification remains **pending**.
- **Risks & notes:**
  - `storage_path` currently references local disk (`resumes/<uuid>.pdf`); object storage (Supabase Storage/S3) will plug in via `storage_provider` in a later sprint.
  - Backfilled legacy rows have `file_size_bytes = 0` and `sha256 = None` (original sizes/hashes not previously recorded).
  - Existing `backend/MockMate.db` remains unstamped until you deliberately adopt Alembic (`stamp 0001_baseline` → `upgrade head`).
  - `ResumeVersion` deletion/GC policy for old local PDF files is not yet implemented (deliberately retained in Batch 2).
- **Git status summary:** Only the files listed in Section 3 changed/added; all 37 Sprint 1.1 untracks (`D`), Sprint 1/1.1/Batch 1 files, and pre-existing `graph.py` diff remain preserved.
