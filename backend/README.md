# TRUSTLEDGER Backend

Django 5.1 · DRF · SimpleJWT · PostgreSQL · Redis · Celery. Serves the TRUSTLEDGER React frontend under `/api/`.

## IMPORTANT: status of this code
This backend was written without being able to install dependencies or run anything. **It has been
syntax-checked (`compileall`) and its internal imports cross-checked, but never executed. The test suite has
never been run.** Do the following before trusting it with real money:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # fill in SECRET_KEY, DB_*, FIELD_ENCRYPTION_KEY, REDIS_URL ...
python manage.py makemigrations accounts core audit members payments donations notifications backups
python manage.py migrate        # also installs the PostgreSQL immutability triggers + trigram indexes
DJANGO_SETTINGS_MODULE=config.settings_test python manage.py test   # fix whatever fails
python manage.py createsuperuser  # then set role=super_admin
```
Migrations are intentionally not shipped: generate them once with `makemigrations` and commit them.
The concurrency test only runs on PostgreSQL (`DB_ENGINE=postgres`); run the suite against Postgres too.

## Run
```bash
docker compose up --build        # db, redis, web, celery worker, celery beat
```
Or: `python manage.py runserver`, `celery -A config worker -l info`, `celery -A config beat -l info`.

## Operational commands
| Command | Purpose |
|---|---|
| `verify_totals` | Recompute every member/donor total from raw rows; non-zero exit on mismatch. Run nightly. |
| `run_backup` | Take a backup now (pg_dump → S3), verify it. |
| `restore_test` | Restore the latest backup into a scratch DB and compare counts. Run monthly. |
| `seed_load_test` | DEBUG-only synthetic data (500k members) for performance checks. |

## Not verified / not done
- Tests, backup to real S3, restore test, MSG91 delivery and PostgreSQL triggers: **untested**.
- Frontend pages not built: donor details, admin management, notification log, backup status, PWA manifest/service worker.
- Tailwind is not used; the frontend uses plain per-page CSS.
- Load figures for 500k+ members are design targets until `seed_load_test` has been run and `EXPLAIN` checked.

See `docs/ARCHITECTURE.md` and `docs/DISASTER_RECOVERY.md`.
