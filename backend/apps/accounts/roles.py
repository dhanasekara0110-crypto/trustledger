from django.db import models


class Role(models.TextChoices):
    SUPER_ADMIN = 'super_admin', 'Super Admin'
    ADMINISTRATOR = 'administrator', 'Administrator'
    PAYMENT_MANAGER = 'payment_manager', 'Payment Manager'
    RECORDS_MANAGER = 'records_manager', 'Records Manager'
    VIEWER = 'viewer', 'Viewer'


ALL_CAPS = [
    'members.view', 'members.manage', 'members.sensitive',
    'payments.view', 'payments.record', 'payments.reverse',
    'donations.view', 'donations.manage', 'donations.reverse',
    'reports.view', 'reports.export',
    'audit.view', 'notifications.view', 'notifications.manage',
    'backups.view', 'admins.manage','expenses.view', 'expenses.record', 'expenses.reverse'
]

ROLE_CAPS = {
    Role.ADMINISTRATOR: {
        'members.view', 'members.manage', 'members.sensitive',
        'payments.view', 'payments.record', 'payments.reverse',
        'donations.view', 'donations.manage', 'donations.reverse',
        'reports.view', 'reports.export', 'audit.view',
        'notifications.view', 'notifications.manage', 'backups.view',
        'expenses.view', 'expenses.record', 'expenses.reverse',
    },
    Role.PAYMENT_MANAGER: {
        'members.view', 'members.sensitive', 'payments.view', 'payments.record', 'payments.reverse',
        'donations.view', 'donations.manage', 'reports.view', 'notifications.view','expenses.view', 'expenses.record',
    },
    Role.RECORDS_MANAGER: {
        'members.view', 'members.manage', 'members.sensitive', 'payments.view', 'reports.view',
    },
    Role.VIEWER: {'members.view', 'payments.view', 'donations.view', 'reports.view','expenses.view'},
}


def caps_for(role):
    if role == Role.SUPER_ADMIN:
        return set(ALL_CAPS)
    return ROLE_CAPS.get(role, set())
