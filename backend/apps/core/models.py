from django.db import models, transaction


class Sequence(models.Model):
    """Gap-tolerant, race-free counters for human IDs (MEM-10001, DON-10001)."""
    name = models.CharField(max_length=40, unique=True)
    value = models.BigIntegerField(default=0)

    @classmethod
    def reserve(cls, name, count=1, start=0):
        """Reserve `count` numbers atomically; returns the first one."""
        with transaction.atomic():
            cls.objects.get_or_create(name=name, defaults={'value': start})
            obj = cls.objects.select_for_update().get(name=name)
            first = obj.value + 1
            obj.value += count
            obj.save(update_fields=['value'])
            return first


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField(max_length=5000)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
