# MySchool Headway backend

FastAPI backend for the MySchool teachers' site. API contract: [../docs/API.md](../docs/API.md),
build plan: [../docs/PLAN.md](../docs/PLAN.md).

## Run locally

Needs Python 3.12+, PostgreSQL, Redis, poppler-utils (`pdftotext`, `pdftoppm`), ffmpeg (`ffprobe`)
and tesseract-ocr (only for the OCR import).

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env          # then fill in the values
.venv/bin/alembic upgrade head
.venv/bin/python -m app.cli create-admin <username> <full name>
.venv/bin/python -m app.cli create-superadmin <username> <full name>   # manages the admins
.venv/bin/uvicorn app.main:app --reload
```

## Import content (once)

The source PDFs and zips are not in git. Point the importers at the folder that has them:

```bash
.venv/bin/python -m importers.media ~/Desktop          # audio + video -> MEDIA_ROOT
.venv/bin/python -m importers.teachers_book ~/Desktop  # answers + transcripts
.venv/bin/python -m importers.lesson_plans             # data/lesson_plans/*.csv
.venv/bin/python -m importers.ocr_transcripts ~/Desktop # OCR transcripts (Upper-Int, Advanced)
.venv/bin/python -m importers.pages ~/Desktop          # book page images -> MEDIA_ROOT/pages
.venv/bin/python -m importers.unit_pages               # unit page ranges (OCR of the page footers)
.venv/bin/python -m importers.hotspots                 # track labels and exercise numbers on the pages
.venv/bin/python -m importers.workbook_answers         # Workbook Answer key pages of each unit
.venv/bin/python -m importers.loose_audio ~/Downloads/"Telegram Desktop"  # Workbook audio sent as single mp3 files
.venv/bin/python -m importers.kids_media ../Kids       # Kids books: units, class audio, videos
.venv/bin/python -m importers.kids_resources ../Kids   # Kids books: PDF worksheets -> MEDIA_ROOT/resources
.venv/bin/python -m importers.reading_audio ..         # Reading books: story audio (run after importers.pages)
```

Run them in this order: the Teacher's Book import links exercises to tracks that
the media import created. All importers are safe to run again.

## Tests

Tests use the `myschool_test` database and Redis DB 15:

```bash
.venv/bin/python -m pytest -q
```

## Run the whole stack locally in Docker

```bash
scripts/local_up.sh     # from the project root; API docs at http://localhost:8088/docs
scripts/local_down.sh   # stop (data is kept)
```

## Run with Docker / deploy

See [../docs/DEPLOY.md](../docs/DEPLOY.md). In short: fill in the root `.env`
(from `.env.example`), `docker compose up -d --build`, then
`scripts/restore_content.sh` and create an admin. Migrations run when the API starts.
