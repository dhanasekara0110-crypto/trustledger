from django.core.management.base import BaseCommand, CommandError

from apps.backups.services import run_restore_test


class Command(BaseCommand):
    help = 'Restore the latest verified backup into a scratch database and verify consistency.'

    def handle(self, *args, **opts):
        t = run_restore_test()
        if not t.passed:
            raise CommandError(f'Restore test FAILED: {t.error}')
        self.stdout.write(self.style.SUCCESS(f'Restore test passed: {t.details}'))
