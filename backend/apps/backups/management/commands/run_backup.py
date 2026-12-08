from django.core.management.base import BaseCommand, CommandError

from apps.backups.services import run_backup


class Command(BaseCommand):
    help = 'Create a verified logical backup in the independent S3 bucket.'

    def handle(self, *args, **opts):
        rec = run_backup()
        if rec.status != 'completed':
            raise CommandError(f'Backup FAILED: {rec.error}')
        self.stdout.write(self.style.SUCCESS(f'Backup verified: {rec.storage_uri} ({rec.size_bytes} bytes)'))
