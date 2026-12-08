from django.core.cache import cache

_KEY = 'tl:summary:version'


def summary_version():
    return cache.get(_KEY, 1)


def bump_summary_version():
    """Called (on commit) after any financial write so dashboards never serve stale totals."""
    try:
        cache.incr(_KEY)
    except ValueError:
        cache.set(_KEY, 2, None)
