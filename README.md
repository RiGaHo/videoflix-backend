# Videoflix backend

Django REST Framework backend for the Developer Akademie Videoflix project.
It provides email activation, cookie-based JWT sessions, password resets, and
an authenticated video catalogue with HLS playback at 480p, 720p and 1080p.

## Run locally

Prerequisites: Git, Docker Engine and Docker Compose. The supplied Dockerfile
installs Python 3.12, FFmpeg and the pinned Python dependencies. PostgreSQL,
Redis, Gunicorn and the Django RQ worker run through the original Compose setup.

```bash
git clone git@github.com:RiGaHo/videoflix-backend.git
cd videoflix-backend
cp .env.template .env
```

Edit `.env`: set `SECRET_KEY`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` and the three
`DJANGO_SUPERUSER_*` values. Keep `DB_HOST=db` and the supplied Redis host names
for Compose. Preserve every existing environment variable name. Do not commit
`.env`.

For local use without an SMTP server, add:

```dotenv
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
FRONTEND_URL=http://127.0.0.1:5500
```

Account emails will appear in the local backend logs. Automated tests use an
isolated in-memory mail backend and do not need SMTP credentials. To use SMTP,
configure the existing `EMAIL_*` and `DEFAULT_FROM_EMAIL` values and omit the
optional `EMAIL_BACKEND` override.

```bash
docker compose up --build
```

`docker-compose up --build` is the equivalent command for older Compose clients.
The entrypoint waits for PostgreSQL, collects static files, runs migrations,
creates the configured superuser if its username is absent, and starts the
queue worker and Gunicorn. The entrypoint must remain executable on Linux;
Git records its executable bit.

Django Admin is at `http://127.0.0.1:8000/admin/`. Its login field accepts the
superuser's **email address**. The entrypoint still identifies this account by
`DJANGO_SUPERUSER_USERNAME`.

Serve the unchanged Academy frontend on `http://127.0.0.1:5500`. Its configured
API address is `http://127.0.0.1:8000/api/`; keep the same host spelling for both
applications so the local SameSite cookies work. Set `FRONTEND_URL` to the
frontend root and list the actual origin in `CSRF_TRUSTED_ORIGINS` if using a
different local port. This list also supplies the allowed credentialed CORS
origins. Activation and reset links use the frontend's `uid` and `token` query
parameters.

## Accounts and videos

Registration creates inactive users and sends an activation link. Login sets
HttpOnly `access_token` and `refresh_token` cookies. Access tokens last 30 minutes,
which accommodates the frontend's 20-minute refresh interval; refresh tokens
last one day. Logout blacklists the refresh token and expires both cookies.
Password-reset links last 24 hours and become invalid after the password changes.

Add videos through Django Admin with a title, description, category and source
file. A thumbnail may be uploaded; otherwise FFmpeg generates one. Category
strings determine frontend grouping. The creation date controls newest-first
ordering.

Saving a new source queues processing after the database commit. The worker
creates all three resolutions before publishing the video in the catalogue.
Metadata edits invalidate the Redis catalogue cache without re-encoding.
Processing status and errors are visible in Admin; saving a failed video retries
it. Replacing the source re-encodes the video and retains its existing thumbnail.
Deleting a video removes its associated files after commit. The Academy queue
uses its prescribed 900-second job timeout.

Playlist and segment requests require JWT authentication. Thumbnails are served
by the backend; original uploads and internal HLS directories are not exposed
as general media URLs. Playlists reference the documented segment URLs with
trailing slashes.

| Method | Route |
| --- | --- |
| POST | `/api/register/` |
| GET | `/api/activate/<uidb64>/<token>/` |
| POST | `/api/login/` |
| POST | `/api/logout/` |
| POST | `/api/token/refresh/` |
| POST | `/api/password_reset/` |
| POST | `/api/password_confirm/<uidb64>/<token>/` |
| GET | `/api/video/` |
| GET | `/api/video/<movie_id>/<resolution>/index.m3u8` |
| GET | `/api/video/<movie_id>/<resolution>/<segment>/` |

## Checks and tests

With the Compose services running:

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py test --noinput
docker compose exec web ruff check .
docker compose exec web coverage run -m django test --settings=core.settings --noinput
docker compose exec web coverage report
```

Tests create a separate PostgreSQL test database, use an isolated Redis cache
prefix and temporary media directories, and generate a short synthetic video
for the FFmpeg/HLS checks. No example videos or demonstration accounts are
included. Own test coverage is separate from the Academy's external PM-test
coverage; those external tests are not included or independently verified here.

After model changes, create and apply migrations with:

```bash
docker compose exec web python manage.py makemigrations
docker compose exec web python manage.py migrate
```

The original Docker and environment template files are preserved. Django's
current `STORAGES` setting provides the WhiteNoise backend originally specified
through the removed `STATICFILES_STORAGE` setting.

## Attribution and license

Developed as part of the Developer Akademie GmbH advanced training program.

The Docker setup and email design/logo components originate from Developer
Akademie. The supplied **Developer Akademie Learning License (Non-commercial)**
applies to those components; its complete unchanged text is in [LICENSE.md](LICENSE.md).
The email logo is a PNG rendition of the supplied SVG. The frontend is supplied
separately and is not part of this backend repository. Third-party Python
packages retain their respective licenses.
