# Afterhours deployment

## Docker development

From the repository root, start Docker Desktop and run:

```powershell
docker compose up --build --wait
docker compose exec backend python manage.py createsuperuser
```

Open http://127.0.0.1:5173. Django is also available at http://127.0.0.1:8000. Source changes are mounted into the containers. SQLite lives in the Compose `sqlite` volume and survives a restart. The Docker database is separate from `backend/db.sqlite3` used by the [standalone workflow](README.md).

Use `AFTERHOURS_WEB_PORT` and `AFTERHOURS_API_PORT` if either local port is in use. Run `docker compose stop` to stop the app and retain its data. If the frontend lockfile changes, run `docker compose run --rm frontend npm ci` to refresh the container's dependency volume.

## Render and Neon

Use a dedicated Neon project and database for Afterhours. Obtain its PostgreSQL connection URL privately. Django's production settings require PostgreSQL and TLS. The default local Django settings still use SQLite.

Import the repository as a Render Blueprint using [render.yaml](render.yaml), or copy those settings into a dedicated free native Python web service. The blueprint does not define a Render database. Supply `DATABASE_URL` from Afterhours Neon, generate a fresh `SECRET_KEY`, and set `DJANGO_CORS_ALLOWED_ORIGINS` to the exact production frontend origin. `DJANGO_SETTINGS_MODULE=config.production` selects production settings. Render provides `RENDER_EXTERNAL_HOSTNAME`; use `DJANGO_ALLOWED_HOSTS` for any additional API hostnames. Use `DJANGO_CSRF_TRUSTED_ORIGINS` only for additional trusted Django form origins.

The build gathers Django's static assets. Startup runs Django migrations against the configured database and starts Gunicorn. Verify the database identity before the first deployment. Check `/healthz` on the Render URL before connecting the frontend.

## Authentication email

Verify an Afterhours sender in Brevo. In Render, set `BREVO_API_KEY` as a secret, set `AFTERHOURS_EMAIL_FROM` to the verified sender address, and set `EMAIL_VERIFICATION_REQUIRED=True` to require email confirmation for new accounts. Password recovery verifies the emailed code first, then allows the account holder to choose a new password using a short-lived, single-use reset token. Ordinary sign-in continues to use email and password. Existing users keep their accounts and roles, but must sign in again once the password-bound token policy is deployed.

For local development, enable `EMAIL_VERIFICATION_REQUIRED=True` in `backend/.env` and leave `BREVO_API_KEY` unset to read test codes in the Django terminal. Never use the local console delivery mode in production.

## Vercel

Import the same repository into a dedicated project and set its Root Directory to `frontend`. Set `VITE_API_BASE_URL` to the Render HTTPS origin and build using the Vite settings in [frontend/vercel.json](frontend/vercel.json). The browser receives this variable in the build, so it must contain only the public API origin. Set Django's allowed CORS origin to the exact Vercel application origin before testing registration and login.
