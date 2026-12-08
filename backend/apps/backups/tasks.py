from celery import shared_task

from . import services


@shared_task
def run_backup_task():
    rec = services.run_backup()
    return rec.status


@shared_task
def check_backup_freshness():
    return services.check_freshness()
