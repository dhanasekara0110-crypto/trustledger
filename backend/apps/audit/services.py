from apps.core.utils import client_ip, jsonable

from .models import AuditLog


def record(*, action, entity_type='', entity_id='', description='', previous=None, new=None,
           reason='', status='success', request=None, actor=None, ip=None):
    """Write one audit row. Call inside the same transaction as the change it describes."""
    if request is not None:
        user = getattr(request, 'user', None)
        if actor is None and user is not None and getattr(user, 'is_authenticated', False):
            actor = user
        if ip is None:
            ip = client_ip(request)
    name = ''
    if actor is not None:
        name = actor.get_full_name().strip() or actor.username
    return AuditLog.objects.create(
        actor=actor, actor_name=name, action=action, entity_type=entity_type, entity_id=str(entity_id),
        description=description[:500], previous_values=jsonable(previous), new_values=jsonable(new),
        reason=(reason or '')[:500], ip_address=ip, status=status,
    )


def snapshot(instance, fields):
    """Plain dict of the named model fields, for previous/new values."""
    return {f: getattr(instance, f) for f in fields}


def diff(before, after):
    keys = [k for k in after if before.get(k) != after.get(k)]
    return {k: before.get(k) for k in keys}, {k: after.get(k) for k in keys}
