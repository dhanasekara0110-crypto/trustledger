# Backups & disaster recovery

## What runs
- Nightly Celery beat task: `pg_dump -Fc` → S3 (SSE-KMS). The dump is only marked **verified** after `pg_restore --list`
  succeeds and size/checksum match what was uploaded. The UI/API reports "healthy" only for a recent verified backup.
- Freshness check: raises an alert/failed record if no verified backup within BACKUP_MAX_AGE_HOURS.
- Monthly: `python manage.py restore_test` restores the newest backup into a scratch database and compares row counts.

## Recommended in addition (infrastructure, not code)
- Managed PostgreSQL (e.g. RDS) with point-in-time recovery enabled and Multi-AZ.
- S3 versioning + Object Lock on the backup bucket; cross-region replication.
- Separate DB credentials: migrations as owner, app as `trustledger_app` (`deploy/sql/roles.sql`).

## Restore procedure
1. Stop web/worker/beat.
2. Download the chosen dump from S3; `pg_restore --list` it.
3. Create an empty database; `pg_restore --no-owner -d <db> dump.pgdump`.
4. Run `python manage.py migrate` (re-installs guards) then `python manage.py verify_totals`.
5. Start services; confirm `/api/backups/status/` and spot-check recent payments.

## Honest status
The backup and restore code paths have **not been executed** against real PostgreSQL/S3. Perform a full
backup + restore drill in staging before go-live and record the result.
