# Deploying the MySchool Headway backend

This guide puts the backend on a Linux server with Docker. Nothing here runs by itself:
every step is a command you run.

What runs on the server (all in Docker, see `docker-compose.yml`):

| Service | What it does |
|---|---|
| `nginx` | The only open port (80). Sends `/api/` to the API and serves audio/video from `/media/` when the link is signed and not expired. |
| `api` | The FastAPI backend. Applies database migrations every time it starts. |
| `postgres` | PostgreSQL 18: teacher accounts and book content. |
| `redis` | Refresh tokens, login rate limit and the content cache. |

## What the server needs

- Linux with Docker Engine and the Docker Compose plugin.
- About 10 GB of free disk: media is 3.1 GB, plus Docker images and the database.
- 2 GB RAM is enough.

## 1. On your computer: prepare the content

The importers need the PDFs, zips, Tesseract and ffmpeg, so they run on your computer,
not on the server. The server gets the finished data:

```bash
scripts/export_content.sh      # writes deploy_bundle/content.dump (about 1 MB)
```

The local development database (port 5433) must be running for this. The dump has the
book content only, no teacher accounts.

The audio and video files are in `media/` (3.1 GB).

## 2. Copy the files to the server

Replace `user@SERVER` and the folder with your own:

```bash
rsync -av --exclude media --exclude .devdb --exclude backend/.venv --exclude .git --exclude local.env ./ user@SERVER:/srv/myschool/
rsync -av --partial media/ user@SERVER:/srv/myschool/media/
```

## 3. Configure

On the server:

```bash
cd /srv/myschool
cp .env.example .env
openssl rand -hex 32           # run three times: POSTGRES_PASSWORD, JWT_SECRET, MEDIA_SECRET
nano .env
```

- `JWT_SECRET` and `MEDIA_SECRET` must be at least 32 characters; the API refuses to start otherwise.
- If the frontend is on another domain, set `CORS_ORIGINS` to its address and
  `MEDIA_BASE_URL` to this server's public address (for example `https://api.example.uz`),
  so the frontend can call the API and play media links.

## 4. Start

```bash
docker compose up -d --build
docker compose ps              # postgres, redis and api should become "healthy"
```

## 5. Load the content and create the admin

```bash
scripts/restore_content.sh                                   # loads deploy_bundle/content.dump
docker compose exec api python -m app.cli create-admin admin "Full Name"   # asks for a password
docker compose exec api python -m app.cli create-superadmin myschool "MySchool"   # the superadmin
```

`restore_content.sh` replaces old content and keeps teacher accounts, so it is safe to run again.

## 6. Check

```bash
curl http://SERVER/api/v1/health
# {"status":"ok","database":"ok","redis":"ok"}
```

Then log in through the API docs at `http://SERVER/docs`, open a track
(`GET /books/elementary-sb/tracks/1.1`) and open its `stream_url` in the browser:
the audio should play. The same link after 2 hours, or with a changed `md5`, must give 403.

## 7. HTTPS

HTTPS needs a domain name whose A record points to the server. Then, on the server:

```bash
sudo scripts/setup_https.sh api.example.uz 8800     # the domain and the HTTP_PORT from .env
```

The script puts the system nginx in front of the backend on ports 80/443 and gets a free
Let's Encrypt certificate with certbot (it asks for your e-mail and for agreement to the
Let's Encrypt terms). The certificate renews itself.

After that, in `.env` set `MEDIA_BASE_URL=https://api.example.uz`, `CORS_ORIGINS` to the
frontend's `https://` address, and `HTTP_PORT=127.0.0.1:8800` so the backend port is
reachable only through HTTPS. Then run `docker compose up -d`.

## 8. Backups

```bash
scripts/backup_db.sh           # saves backups/myschool-<date>.dump
```

Nightly with cron (`crontab -e`):

```
0 3 * * * cd /srv/myschool && scripts/backup_db.sh >> backups/backup.log 2>&1
```

Copy the `backups/` folder to another machine from time to time.

## 9. Updating

```bash
# copy the new code (step 2, first rsync line), then:
docker compose up -d --build   # migrations run automatically when the API starts
docker compose restart nginx   # only needed when nginx/templates changed
```

If the content changed on your computer, run `scripts/export_content.sh` again, copy
`deploy_bundle/` (and new files in `media/`, e.g. `media/pages/`) and run
`scripts/restore_content.sh` on the server. Note: a restore gives exercises new ids.

## Troubleshooting

| Problem | What to check |
|---|---|
| `api` keeps restarting | `docker compose logs api`: usually a missing or short secret in `.env`. |
| Media links give 403 | The link is older than 2 hours, or nginx and the API see different `MEDIA_SECRET` values (both read `.env`; restart both after a change). |
| Media links give 404 | `MEDIA_DIR` in `.env` does not point to the folder with `audio/` and `video/`. |
| Frontend gets CORS errors | Its exact address (with `https://`, no trailing slash) is missing in `CORS_ORIGINS`. |
