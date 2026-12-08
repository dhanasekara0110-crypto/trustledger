from django.db import models


class ImmutableRecordError(Exception):
    """Raised when code tries to modify or delete a protected financial / audit record."""


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ImmutableRecordError('This table is append-only.')

    def bulk_update(self, *args, **kwargs):
        raise ImmutableRecordError('This table is append-only.')

    def delete(self):
        raise ImmutableRecordError('This table is append-only.')


class AppendOnlyModel(models.Model):
    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableRecordError(f'{type(self).__name__} records cannot be modified.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError(f'{type(self).__name__} records cannot be deleted.')


class FinancialQuerySet(models.QuerySet):
    """Financial rows can never be deleted; only whitelisted status columns may change."""
    mutable = frozenset({'status'})

    def update(self, **kwargs):
        if set(kwargs) - self.mutable:
            raise ImmutableRecordError('Financial records are immutable; use a reversal.')
        return super().update(**kwargs)

    def bulk_update(self, *args, **kwargs):
        raise ImmutableRecordError('Financial records are immutable.')

    def delete(self):
        raise ImmutableRecordError('Financial records can never be deleted.')
