# MySchool Headway backend

FastAPI backend for the MySchool teachers' site. API contract: [../docs/API.md](../docs/API.md),
build plan: [../docs/PLAN.md](../docs/PLAN.md).

## Run locally

Needs Python 3.12+, PostgreSQL, Redis, poppler-utils (`pdftotext`, `pdftoppm`), ffmpeg (`ffprobe`)
and tesseract-ocr (only for the OCR import).

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env          # then fill in the values
.venv/bin/alembic upgrade head
.venv/bin/python -m app.cli create-admin <username> <full name>
.venv/bin/uvicorn app.main:app --reload
```

## Import content (once)

The source PDFs and zips are not in git. Point the importers at the folder that has them:

```bash
.venv/bin/python -m importers.media ~/Desktop          # audio + video -> MEDIA_ROOT
.venv/bin/python -m importers.teachers_book ~/Desktop  # answers + transcripts
.venv/bin/python -m importers.lesson_plans             # data/lesson_plans/*.csv
.venv/bin/python -m importers.ocr_transcripts ~/Desktop # OCR transcripts (Upper-Int, Advanced)
```

Run them in this order: the Teacher's Book import links exercises to tracks that
the media import created. All importers are safe to run again.

## Tests

Tests use the `myschool_test` database and Redis DB 15:

```bash
.venv/bin/python -m pytest -q
```

## Run with Docker

```bash
cp .env.example .env                   # Postgres settings for compose
docker compose up -d --build
docker compose exec api alembic upgrade head
```

Put the real `MEDIA_SECRET` value into `nginx/nginx.conf` (replace
`MEDIA_SECRET_PLACEHOLDER`); it must equal `MEDIA_SECRET` in `backend/.env`.
