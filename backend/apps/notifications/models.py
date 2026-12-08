from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        PAYMENT_RECORDED = 'payment_recorded', 'Payment recorded'
        PAYMENT_CORRECTED = 'payment_corrected', 'Payment corrected'
        PAYMENT_REVERSED = 'payment_reversed', 'Payment reversed'
        DONATION_RECEIPT = 'donation_receipt', 'Donation receipt'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        SENDING = 'sending', 'Sending'
        SENT = 'sent', 'Sent to provider'
        DELIVERED = 'delivered', 'Delivered'
        FAILED = 'failed', 'Failed'
        SKIPPED = 'skipped', 'Skipped'

    kind = models.CharField(max_length=24, choices=Kind.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    recipient_phone = models.CharField(max_length=10)
    message = models.TextField()
    template_vars = models.JSONField(default=dict, blank=True)
    dedupe_key = models.CharField(max_length=120, unique=True)  # one SMS per event, ever
    member = models.ForeignKey('members.Member', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    donor = models.ForeignKey('donations.Donor', null=True, blank=True, on_delete=models.PROTECT, related_name='+')
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=500, blank=True)
    provider_ref = models.CharField(max_length=120, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [models.Index(fields=['status', 'created_at'])]
