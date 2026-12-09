from decimal import Decimal

from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import User
from apps.accounts.roles import Role
from apps.members.models import Member

PASSWORD = 'Str0ng-Pass-9917'


class Base(APITestCase):
    def _pre_setup(self):
        super()._pre_setup()
        cache.clear()  # summary cache must never leak between tests

    def user(self, role=Role.SUPER_ADMIN, username=None, **kw):
        username = username or role.value if hasattr(role, 'value') else (username or role)
        return User.objects.create_user(username=username, email=f'{username}@example.in', password=PASSWORD,
                                        role=role, **kw)

    def client_for(self, role):
        u = self.user(role)
        c = APIClient()
        c.force_authenticate(u)
        c.user = u
        return c

    def member(self, creator=None, **kw):
        defaults = dict(name='Asha Devi', mobile='9876543210')
        defaults.update(kw)
        return Member.objects.create(created_by=creator or User.objects.first(), **defaults)

    def pay(self, client, member, amount, method='cash', **extra):
        body = {'member': member.pk, 'amount': str(amount), 'method': method, **extra}
        return client.post('/api/payments/', body, format='json')

    @staticmethod
    def D(x):
        return Decimal(str(x))