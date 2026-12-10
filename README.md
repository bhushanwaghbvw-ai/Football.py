# AQM Tournament Scoreboard

The planned product organizes tournaments across AQM branches and sports including chess, tennis, football, and cricket. Its architecture uses a Django-rendered UI, a FastAPI service that owns application data and authorization, and PostgreSQL. Local development uses Docker Compose.

The implementation completed through Sprint 4 is the football-only first vertical slice. The public home page lists football match scores and refreshes them every five seconds. Sprint 5 has started with branch administration and branch-scoped teams/grounds (T-025). The initial AQM branch names and mapping of existing records are still awaiting confirmation; tournament competitions, sport-specific results, and the multi-sport dashboard remain unfinished. Do not treat the dashboard as multi-sport capable yet.

## Requirements

- Docker Desktop with Docker Compose
- Python 3.11+ only if running tests outside Docker

## Start locally

1. Copy `.env.example` to `.env`.
2. Keep the example values only for local development. Set a `BOOTSTRAP_ADMIN_USERNAME` and `BOOTSTRAP_ADMIN_PASSWORD` in `.env`. Development accepts bootstrap passwords of at least 8 characters; every other environment requires at least 12 characters. Never use a shared or development password outside your local machine. The current implementation uses usernames; confirm open product decision D-006 before treating that as final.
3. Start the services from PowerShell:

   ```powershell
   docker compose up --build -d
   ```

   Compose applies the API-owned PostgreSQL migrations before starting FastAPI.
4. Create the first administrator:

   ```powershell
   docker compose exec api python -m app.bootstrap_admin
   ```

   The command refuses to replace an existing administrator. The bootstrap credentials are read from `.env`.
5. Open <http://localhost:8000>. Sign in with the bootstrap administrator credentials.
6. To stop the services, run `docker compose down`. Persistent local database data remains in the `postgres_data` volume. Use `docker compose down -v` only when intentionally deleting local data.

The API health endpoints are `http://localhost:18001/health/live` and `http://localhost:18001/health/ready`. PostgreSQL is exposed only on the local loopback interface at port 5433 for development tools.

## Free demo deployment (Render + Neon)

The root `render.yaml` defines free Render Docker Web Services for the FastAPI API and Django UI in Singapore, matching the recommended Neon region. It pins deployments to `Fit-1`, generates independent API/UI secrets, and prompts for environment-specific values rather than storing credentials in Git.

1. Create a PostgreSQL project on [Neon](https://neon.com/) and copy its connection string. Use the direct connection string with SSL enabled.
2. In Render, create a Blueprint from this GitHub repository and select the `Fit-1` branch. Review and deploy the two services defined in `render.yaml`.
3. When prompted, set the API service's `DATABASE_URL` to the Neon connection string. Keep the generated `JWT_SECRET`.
4. After both services have their Render URLs, set the API service's `API_ALLOWED_ORIGINS` to the UI URL, including `https://`.
5. Set the UI service's `DJANGO_ALLOWED_HOSTS` to its Render hostname without `https://`, `DJANGO_CSRF_TRUSTED_ORIGINS` to the full UI URL including `https://`, and `API_BASE_URL` to the full API URL including `https://`. Keep the generated `DJANGO_SECRET_KEY`.
6. Wait for the API health check at `/health/ready` and the UI health check at `/health/` to pass.
7. Create the initial administrator from a trusted local machine after installing `requirements.txt`. Set temporary process environment values for `APP_ENV=production`, `DEBUG=false`, `DATABASE_URL` (Neon), the same `JWT_SECRET` as the API, `PYTHONPATH` to the repository's `api` directory, and `BOOTSTRAP_ADMIN_USERNAME` / `BOOTSTRAP_ADMIN_PASSWORD` (at least 12 characters). From the repository root, run `python -m app.bootstrap_admin`; then remove the temporary bootstrap credentials and database/secret variables. Never commit or share these values.

Share the public UI URL with viewers. New viewers can create an account at `/signup/` using a name, mobile number, and password, then sign in with that mobile number at `/login/`. Public sign-up creates viewer accounts only; administrators must create referee and administrator accounts. Mobile numbers are not SMS-verified in this release.

This is a demo deployment, not a production recommendation: Render free services can sleep when idle and take about a minute to wake. Neon Free has usage and recovery limitations; retain independent backups before storing important tournament data. Check the current [Render free plan limitations](https://render.com/docs/free) and [Neon plans](https://neon.com/docs/introduction/plans) before deploying.

## Run tests

```powershell
python -m pip install -r requirements.txt
python -m pytest
```

Docker Compose applies migrations on API startup. Check the current PostgreSQL migration from the container with `docker compose exec api alembic -c api/alembic.ini current`.

## Security and deployment notes

- The example environment file contains development-only values. Never deploy those values or commit a real `.env` file.
- Production must use independently generated Django and JWT secrets, HTTPS, a managed PostgreSQL database, and environment-provided configuration.
- Django forms use CSRF protection. FastAPI validates the bearer token and current account role on every protected request.
- The UI talks to FastAPI server-to-server; it does not connect to PostgreSQL.
- For a trusted-network demo only, set `BIND_ADDRESS` to the machine's private LAN IP and add that IP to `DJANGO_ALLOWED_HOSTS`. Share `http://<private-lan-ip>:8000` only with trusted devices on that network. Keep the API and database bound to loopback; do not expose development services to the public internet.
- Schedule conflict detection uses each fixture's editable planning duration (default 120 minutes, limited to 30–360 minutes); this is not a sport-rule match clock. An administrator may explicitly override a detected overlap only by supplying a reason, which is recorded in the audit history.
