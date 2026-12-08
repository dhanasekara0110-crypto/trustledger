"""Settings for the automated test run: SQLite, eager Celery, fast hashing, no throttling limits."""
import os

os.environ.setdefault('DJANGO_DEBUG', 'true')
os.environ['DB_ENGINE'] = 'sqlite'
os.environ.pop('REDIS_URL', None)

from .settings import *  # noqa: E402,F401,F403

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
AUTH_PASSWORD_VALIDATORS = []
CELERY_TASK_ALWAYS_EAGER = True
INSTALL_DB_GUARDS = False
SMS_PROVIDER = 'console'
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    'DEFAULT_THROTTLE_RATES': {k: '100000/min' for k in ('user', 'login', 'mfa', 'password_reset', 'contact')},
}
REFRESH_COOKIE_SECURE = False
LOGGING = {'version': 1, 'disable_existing_loggers': True, 'handlers': {'null': {'class': 'logging.NullHandler'}}, 'root': {'handlers': ['null']}}
