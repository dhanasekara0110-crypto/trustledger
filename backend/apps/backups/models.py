from django.db import models


class BackupRecord(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'running', 'Running'
        COMPLETED = 'completed', 'Completed and verified'
        FAILED = 'failed', 'Failed'

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    size_bytes = models.BigIntegerField(null=True, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    storage_uri = models.CharField(max_length=500, blank=True)
    verified = models.BooleanField(default=False)  # only True after readable-dump AND remote size check pass
    row_counts = models.JSONField(default=dict, blank=True)
    retention_until = models.DateTimeField(null=True, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ['-started_at']


class RestoreTest(models.Model):
    backup = models.ForeignKey(BackupRecord, on_delete=models.PROTECT, related_name='restore_tests')
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    passed = models.BooleanField(default=False)
    details = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ['-started_at']
