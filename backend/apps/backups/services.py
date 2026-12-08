"""Logical PostgreSQL backups to an independent, encrypted S3 bucket, plus restore testing.

A backup is marked COMPLETED/verified only after: pg_dump succeeded, `pg_restore --list` can read the
dump, the upload finished, and the object in S3 has the exact size and checksum metadata we computed.
Anything else is recorded as FAILED and alerts. This complements (does not replace) RDS automated
backups / PITR, which AWS manages and this app cannot observe.

NOTE: needs the `pg_dump`/`pg_restore` binaries and AWS credentials (instance role) on the worker. This
code path is not exercised by the unit tests (they run on SQLite) - run `manage.py run_backup` and
`manage.py restore_test` once in staging before relying on it.
"""
import hashlib
import logging
import os
import subprocess
import tempfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.mail import mail_admins, send_mail
from django.db import connection
from django.db.models import Sum
from django.utils import timezone

from .models import BackupRecord, RestoreTest

log = logging.getLogger(__name__)


def _db_env():
    cfg = settings.DATABASES['default']
    if 'postgresql' not in cfg['ENGINE']:
        raise RuntimeError('Backups require PostgreSQL.')
    env = os.environ.copy()
    env['PGPASSWORD'] = cfg.get('PASSWORD', '')
    env['PGSSLMODE'] = cfg.get('OPTIONS', {}).get('sslmode', 'require')
    args = ['-h', cfg['HOST'], '-p', str(cfg['PORT']), '-U', cfg['USER']]
    return cfg, env, args


def _counts():
    from apps.audit.models import AuditLog
    from apps.donations.models import Donation
    from apps.members.models import Member
    from apps.payments.models import Payment
    return {'members': Member.objects.count(), 'payments': Payment.objects.count(),
            'donations': Donation.objects.count(), 'audit_logs': AuditLog.objects.count()}


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def alert(subject, body):
    log.critical('%s: %s', subject, body)
    if settings.ALERT_EMAILS:
        try:
            send_mail(f'[{settings.ORG_NAME}] {subject}', body, settings.DEFAULT_FROM_EMAIL, settings.ALERT_EMAILS)
        except Exception:
            log.exception('Could not send backup alert email')


def _s3():
    import boto3
    return boto3.client('s3')


def run_backup():
    rec = BackupRecord.objects.create(row_counts=_counts())
    try:
        if not settings.BACKUP_S3_BUCKET:
            raise RuntimeError('BACKUP_S3_BUCKET is not configured.')
        cfg, env, args = _db_env()
        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / f'trustledger-{timezone.now():%Y%m%dT%H%M%SZ}.dump'
            subprocess.run(['pg_dump', '-Fc', *args, '-d', cfg['NAME'], '-f', str(dump)], check=True, env=env,
                           capture_output=True, timeout=3600)
            subprocess.run(['pg_restore', '--list', str(dump)], check=True, capture_output=True, timeout=600)
            size, digest = dump.stat().st_size, _sha256(dump)
            if size == 0:
                raise RuntimeError('Dump file is empty.')
            key = f'{settings.BACKUP_S3_PREFIX}/{timezone.now():%Y/%m/%d}/{dump.name}'
            extra = {'ServerSideEncryption': 'aws:kms' if settings.BACKUP_KMS_KEY_ID else 'AES256',
                     'Metadata': {'sha256': digest}}
            if settings.BACKUP_KMS_KEY_ID:
                extra['SSEKMSKeyId'] = settings.BACKUP_KMS_KEY_ID
            s3 = _s3()
            s3.upload_file(str(dump), settings.BACKUP_S3_BUCKET, key, ExtraArgs=extra)
            head = s3.head_object(Bucket=settings.BACKUP_S3_BUCKET, Key=key)
            if head['ContentLength'] != size or head.get('Metadata', {}).get('sha256') != digest:
                raise RuntimeError('Uploaded object does not match the local dump (size/checksum).')
        rec.status, rec.verified = BackupRecord.Status.COMPLETED, True
        rec.size_bytes, rec.sha256 = size, digest
        rec.storage_uri = f's3://{settings.BACKUP_S3_BUCKET}/{key}'
        rec.retention_until = timezone.now() + timedelta(days=settings.BACKUP_RETENTION_DAYS)
    except Exception as exc:
        rec.status, rec.verified = BackupRecord.Status.FAILED, False
        rec.error = str(exc)[:2000]
        alert('BACKUP FAILED', rec.error)
    rec.finished_at = timezone.now()
    rec.save()
    return rec


def run_restore_test():
    """Restore the latest verified backup into a scratch database and check internal consistency."""
    backup = (BackupRecord.objects.filter(status=BackupRecord.Status.COMPLETED, verified=True)
              .order_by('-finished_at').first())
    if backup is None:
        raise RuntimeError('No verified backup to test.')
    test = RestoreTest.objects.create(backup=backup)
    scratch = 'trustledger_restore_test'
    cfg, env, args = _db_env()
    try:
        bucket, _, key = backup.storage_uri.removeprefix('s3://').partition('/')
        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / 'restore.dump'
            _s3().download_file(bucket, key, str(dump))
            if _sha256(dump) != backup.sha256:
                raise RuntimeError('Downloaded backup checksum differs from the recorded checksum.')
            subprocess.run(['dropdb', '--if-exists', *args, scratch], check=True, env=env, capture_output=True)
            subprocess.run(['createdb', *args, scratch], check=True, env=env, capture_output=True)
            subprocess.run(['pg_restore', '--no-owner', *args, '-d', scratch, str(dump)], check=True, env=env,
                           capture_output=True, timeout=7200)
            q = ('SELECT (SELECT count(*) FROM members_member), (SELECT count(*) FROM payments_payment),'
                 ' (SELECT count(*) FROM donations_donation), (SELECT count(*) FROM audit_auditlog),'
                 " (SELECT coalesce(sum(amount),0) FROM payments_payment WHERE status='confirmed'),"
                 ' (SELECT coalesce(sum(total_contribution),0) FROM members_member)')
            out = subprocess.run(['psql', *args, '-d', scratch, '-At', '-F', '|', '-c', q], check=True, env=env,
                                 capture_output=True, text=True).stdout.strip().split('|')
            members, payments, donations, audits, pay_sum, member_sum = out
            details = {'members': int(members), 'payments': int(payments), 'donations': int(donations),
                       'audit_logs': int(audits), 'confirmed_payments_sum': pay_sum, 'members_total_sum': member_sum}
            if pay_sum != member_sum:
                raise RuntimeError(f'Restored data is inconsistent: payments {pay_sum} != member totals {member_sum}')
            for k in ('members', 'payments', 'donations', 'audit_logs'):
                if details[k] < backup.row_counts.get(k, 0):
                    raise RuntimeError(f'Restored {k} ({details[k]}) is below the count at backup time.')
        test.passed, test.details = True, details
    except Exception as exc:
        test.passed, test.error = False, str(exc)[:2000]
        alert('RESTORE TEST FAILED', test.error)
    finally:
        subprocess.run(['dropdb', '--if-exists', *args, scratch], env=env, capture_output=True)
    test.finished_at = timezone.now()
    test.save()
    return test


def status_payload():
    now = timezone.now()
    ok = (BackupRecord.objects.filter(status=BackupRecord.Status.COMPLETED, verified=True)
          .order_by('-finished_at').first())
    failures = BackupRecord.objects.filter(status=BackupRecord.Status.FAILED)[:5]
    last_test = RestoreTest.objects.first()
    fresh = bool(ok and now - ok.finished_at < timedelta(hours=settings.BACKUP_MAX_AGE_HOURS))
    return {
        'healthy': fresh,
        'message': ('Latest verified backup is recent.' if fresh else
                    'No recent verified backup. Investigate immediately.' if ok else
                    'No verified backup has ever completed.'),
        'last_successful_backup': None if ok is None else {
            'finished_at': ok.finished_at, 'size_bytes': ok.size_bytes, 'storage_uri': ok.storage_uri,
            'sha256': ok.sha256, 'retention_until': ok.retention_until},
        'retention_days': settings.BACKUP_RETENTION_DAYS,
        'total_stored_bytes': BackupRecord.objects.filter(verified=True).aggregate(s=Sum('size_bytes'))['s'] or 0,
        'recent_failures': [{'started_at': f.started_at, 'error': f.error} for f in failures],
        'latest_restore_test': None if last_test is None else {
            'finished_at': last_test.finished_at, 'passed': last_test.passed, 'error': last_test.error,
            'details': last_test.details},
        'notes': 'RDS automated backups and point-in-time recovery are managed in AWS and are not visible here.',
    }


def check_freshness():
    payload = status_payload()
    if not payload['healthy']:
        alert('BACKUP STALE', payload['message'])
    return payload['healthy']
