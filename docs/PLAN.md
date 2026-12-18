# Implementation plan — MySchool Headway backend

How we build the backend described in [API.md](API.md). Work goes in phases;
each phase ends with something that runs and can be tested.

## Stack

- **Python 3.12, FastAPI**, Pydantic v2
- **PostgreSQL 16** (SQLAlchemy 2 + Alembic migrations)
- **Redis 7**: refresh tokens, login rate limit, response cache
- **nginx**: reverse proxy, HTTPS, media streaming (`secure_link` module)
- **Docker Compose**: `api`, `postgres`, `redis`, `nginx`
- Tools for import: `pdftotext` (poppler), `tesseract` (OCR), `ffprobe`/`ffmpeg`
- Tests: `pytest` + `httpx`

## Project layout

```
backend/
  app/
    main.py            # FastAPI app, routers, error handlers
    config.py          # settings from .env
    db.py              # engine, session
    redis.py           # redis client
    security.py        # password hashing, JWT, signed media links
    models/            # SQLAlchemy models (one file per area)
    schemas/           # Pydantic request/response models
    routers/           # auth, books, exercises, tracks, videos, lessons, admin
    services/          # logic used by routers (cache, auth, content)
  importers/           # one-time content import scripts
    media.py           # unzip, clean, register audio/video
    teachers_book.py   # parse answers + transcripts from Teacher's Books
    ocr_transcripts.py # OCR audioscripts (Upper-Int, Advanced)
    lesson_plans.py    # import lesson plans
    report.py          # check what is missing after import
  migrations/          # Alembic
  tests/
docker-compose.yml
nginx/
docs/
```

Every code file stays under 300 lines.

## Data model

| Table | Main fields |
|---|---|
| `users` | id, username (unique), full_name, password_hash, role (`admin`/`teacher`), is_active, created_at |
| `books` | id (`elementary-sb`), level, part, title, edition, answers_available, transcripts_available |
| `units` | id, book_id, number, title |
| `sections` | id, unit_id, title, position |
| `exercises` | id, section_id, number, page, instruction |
| `answers` | id, exercise_id, item, text, position |
| `tracks` | id, book_id, unit_id, code (`1.13`), title, duration_sec, file_path, transcript |
| `exercise_tracks` | exercise_id, track_id |
| `videos` | id, book_id, unit_id, kind (`opener`/`main`), title, duration_sec, file_path |
| `lessons` | id, level, number, unit_number, title, sb_pages, tb_pages, wb_homework_pages, extra (JSON) |

Refresh tokens live in Redis (key per token id, TTL 7 days), not in Postgres.

---

## Phases

### Phase 0 — Project setup
- Docker Compose with `api`, `postgres`, `redis`, `nginx`.
- `config.py` reads `.env`; add `.env.example` with variable names only.
- Alembic set up, `/health` endpoint, error handler with the shared error format.
- **Done when:** `docker compose up` starts and `GET /api/v1/health` returns `ok`.

### Phase 1 — Users, auth, admin
- `users` table and migration.
- Password hashing (argon2), JWT access (60 min) + refresh (7 days, rotated, stored in Redis).
- Login rate limit in Redis (5 failures / 15 min per username).
- `/auth/*` and `/admin/teachers*` endpoints.
- CLI command to create the first admin: `python -m app.cli create-admin`.
- **Done when:** tests cover login, refresh, logout, blocked user, admin-only access.

### Phase 2 — Media import and streaming
- `importers/media.py`:
  - unzip into `source/`, skip `__MACOSX` and `._*` files;
  - parse file names → book, unit, track code
    (`Headway5e_Elem_SB_1.13.mp3`, `Headway 5E_Elementary WB_2.4.mp3`,
    `HW5e_Elem_-_Unit_01_-_London.mp4`, `Headway_Openers_-_Elementary_-_Unit_1.mp4`);
  - copy into `media/audio/<book>/<code>.mp3` and
    `media/video/<book>/unit-NN-<kind>.mp4`;
  - read duration with `ffprobe`; register rows in `books`, `units`, `tracks`, `videos`.
- Check video sizes/bitrate. If files are heavy for the e-board, re-encode
  to 720p with `ffmpeg` (decide after measuring).
- nginx `secure_link` config; `security.py` builds signed links (2 h).
- Track and video endpoints.
- **Done when:** a track opened through `stream_url` plays and seeks in the browser;
  an expired link returns 403.

### Phase 3 — Teacher's Book parser (answers + transcripts)
For Beginner, Elementary, Pre-Intermediate, Intermediate.
- `pdftotext` (no layout) → plain text.
- Remove noise: page headers/footers, page numbers, copyright lines, watermark.
- Detect structure:
  - unit headers (`Unit 1 • Getting to know you`);
  - section titles;
  - exercise lines (`6 e 1.11 Read the questions...` → exercise 6, track 1.11);
  - `Answers` / `Answers and audioscript` blocks → answers;
  - audioscript headings (`e 1.11 What happened next?`) → transcript of track 1.11.
- Start with Pre-Intermediate, then run on the other three books and fix differences.
- Fill `sections`, `exercises`, `answers`, `exercise_tracks`, `tracks.transcript`.
- `importers/report.py` prints: tracks without audio, audio without transcript,
  exercises with a track that does not exist.
- **Done when:** the report shows no big gaps, and 10 random exercises per book
  match the PDF (manual spot check).

### Phase 4 — Content API and cache
- `/books`, `/books/{id}/units`, `/books/{id}/units/{n}`, `/exercises/{id}`,
  `/books/{id}/units/{n}/answers`.
- Redis cache for content responses (content is static: long TTL, cleared by
  the import scripts).
- **Done when:** all content endpoints have tests, and responses match API.md.

### Phase 5 — Lesson plans
- The 4 lesson plan PDFs are Excel exports with messy columns. Extract with
  `pdftotext -layout`, convert to a clean CSV (this conversion can go to a
  free AI helper, then check), import with `importers/lesson_plans.py`.
- Link lessons to exercises/tracks/videos by Student's Book page ranges.
- `/courses/{level}/lessons*` endpoints.
- **Done when:** lessons 1–5 of each level match the PDF.

### Phase 6 — OCR transcripts (Upper-Intermediate, Advanced) — done
Result: Upper-Intermediate 26 of 156 tracks (the book prints only some scripts),
Advanced 116 of 142 (21 labels only point to a unit page). Track labels are found
by colour, then each column is OCR'd separately (`--psm 4`).

- Audioscript pages of the Student's Book (Upper-Int: about pages 145–151).
- Run tesseract twice per page: normal (text) and inverted colours (the white
  track numbers on dark labels, e.g. `3.10`). Split text by track numbers.
- Fix common OCR errors (`|` → `I`, `:` → `.'`).
- **Done when:** transcripts are attached to tracks and the report shows coverage.

### Phase 7 — Deployment — prepared, not deployed
Everything for the server is ready (Docker, scripts, docs/DEPLOY.md). Putting it on a
server waits for the user's decision.

- Server with enough disk: media is about **3.1 GB** (video ~2.1 GB, audio ~1 GB).
- HTTPS (Let's Encrypt), nginx gzip for JSON, backups of Postgres.
- Hand the API to the frontend developer with a test teacher account.

### Later (not in v1)
- Exams (wait for the manager's decision).
- Workbook answers (answer keys are scanned → OCR).
- Answers for Upper-Intermediate and Advanced (need Teacher's Books).

---

## Open questions

1. **Hosting:** which server, and who pays for it?
2. **Copyright:** the material belongs to Oxford University Press; the
   Teacher's Book copies are unofficial. The site is teachers-only, but the
   manager should know this.
3. **Exercise page numbers:** the Teacher's Book may not give the Student's
   Book page for every exercise. Lessons need pages to link content; check
   in Phase 3.
4. `ELEMENTARY LESSON PLAN X.pdf`: what does "X" mean (final or old version)?
