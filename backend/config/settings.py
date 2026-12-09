import os
from datetime import timedelta
from pathlib import Path

from celery.schedules import crontab
from corsheaders.defaults import default_headers
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

from .secrets import load_aws_secrets  # noqa: E402

load_aws_secrets()


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    return str(os.environ.get(name, default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [x.strip() for x in os.environ.get(name, default).split(',') if x.strip()]


DEBUG = env_bool('DJANGO_DEBUG', False)
SECRET_KEY = env('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'insecure-dev-key-do-not-use-in-production-0123456789'
    else:
        raise ImproperlyConfigured('DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false.')

ALLOWED_HOSTS = env_list('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1')
ORG_NAME = env('ORG_NAME', 'TRUSTLEDGER')
FRONTEND_URL = env('FRONTEND_URL', 'http://localhost:5173').rstrip('/')
FIELD_ENCRYPTION_KEY = env('FIELD_ENCRYPTION_KEY', '')
NUM_PROXIES = int(env('NUM_PROXIES', '0'))

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
    'corsheaders',
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'drf_spectacular',
    'apps.core',
    'apps.accounts',
    'apps.audit',
    'apps.members',
    'apps.payments',
    'apps.donations',
    'apps.notifications',
    'apps.reports',
    'apps.backups',
    'apps.expenses',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'apps.core.middleware.SecurityHeadersMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': ['django.template.context_processors.request']},
}]

# ---------------------------------------------------------------- database
if env('DB_ENGINE', 'postgres') == 'sqlite':
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
else:
    _pool = env_bool('DB_POOL', False)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': env('DB_NAME', 'trustledger'),
            'USER': env('DB_USER', 'trustledger'),
            'PASSWORD': env('DB_PASSWORD', ''),
            'HOST': env('DB_HOST', 'localhost'),
            'PORT': env('DB_PORT', '5432'),
            'CONN_MAX_AGE': 0 if _pool else int(env('DB_CONN_MAX_AGE', '60')),
            'CONN_HEALTH_CHECKS': not _pool,
            'OPTIONS': {'sslmode': env('DB_SSLMODE', 'prefer' if DEBUG else 'require')},
        }
    }
    if _pool:
        DATABASES['default']['OPTIONS']['pool'] = {'min_size': 2, 'max_size': int(env('DB_POOL_MAX', '20'))}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
INSTALL_DB_GUARDS = env_bool('INSTALL_DB_GUARDS', True)

# ------------------------------------------------------------------- cache
if env('REDIS_URL'):
    CACHES = {'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': env('REDIS_URL'),
        'OPTIONS': {'CLIENT_CLASS': 'django_redis.client.DefaultClient'},
    }}
else:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}

# -------------------------------------------------------------------- auth
AUTH_USER_MODEL = 'accounts.User'
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 12}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
PASSWORD_RESET_TIMEOUT = 3600
LOGIN_MAX_FAILURES = int(env('LOGIN_MAX_FAILURES', '5'))
LOGIN_LOCK_MINUTES = int(env('LOGIN_LOCK_MINUTES', '15'))

JWT_ACCESS_MINUTES = int(env('JWT_ACCESS_MINUTES', '15'))
JWT_REFRESH_HOURS = int(env('JWT_REFRESH_HOURS', '12'))
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=JWT_ACCESS_MINUTES),
    'REFRESH_TOKEN_LIFETIME': timedelta(hours=JWT_REFRESH_HOURS),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': False,
    'AUTH_HEADER_TYPES': ('Bearer',),
}
REFRESH_COOKIE_NAME = 'tl_refresh'
REFRESH_COOKIE_PATH = '/api/auth/'
REFRESH_COOKIE_SECURE = not DEBUG
REFRESH_COOKIE_SAMESITE = env('REFRESH_COOKIE_SAMESITE', 'Strict')

# -------------------------------------------------------------------- DRF
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework_simplejwt.authentication.JWTAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['apps.core.permissions.RolePermission'],  # deny by default
    'DEFAULT_PAGINATION_CLASS': 'apps.core.pagination.StandardPagination',
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.UserRateThrottle',
        'rest_framework.throttling.ScopedRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'user': '600/min',
        'login': '10/min',
        'mfa': '10/min',
        'password_reset': '5/hour',
        'contact': '5/hour',
    },
    'NUM_PROXIES': NUM_PROXIES,
    'EXCEPTION_HANDLER': 'apps.core.exceptions.exception_handler',
    'PAGE_SIZE': 10,
}
SPECTACULAR_SETTINGS = {'TITLE': 'TRUSTLEDGER API', 'VERSION': '1.0.0', 'SERVE_INCLUDE_SCHEMA': False}
ENABLE_API_DOCS = DEBUG or env_bool('ENABLE_API_DOCS', False)

# -------------------------------------------------------------------- CORS
CORS_ALLOWED_ORIGINS = env_list('CORS_ALLOWED_ORIGINS', 'http://localhost:5173')
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = list(default_headers) + ['idempotency-key', 'x-tl-client']
CORS_EXPOSE_HEADERS = ['content-disposition']

# ---------------------------------------------------------------- security
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = None
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
X_FRAME_OPTIONS = 'DENY'
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

# ------------------------------------------------------------ i18n / time
LANGUAGE_CODE = 'en-in'
TIME_ZONE = 'Asia/Kolkata'
USE_TZ = True
USE_I18N = False

# ----------------------------------------------------------------- celery
CELERY_BROKER_URL = env('REDIS_URL', 'memory://')
CELERY_RESULT_BACKEND = None
CELERY_TASK_ALWAYS_EAGER = env_bool('CELERY_TASK_ALWAYS_EAGER', False)
CELERY_TASK_ACKS_LATE = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    'retry-stuck-notifications': {'task': 'apps.notifications.tasks.retry_pending_notifications', 'schedule': 300},
    'nightly-backup': {'task': 'apps.backups.tasks.run_backup_task', 'schedule': crontab(hour=2, minute=0)},
    'backup-freshness-check': {'task': 'apps.backups.tasks.check_backup_freshness', 'schedule': crontab(minute=15)},
}

# ------------------------------------------------------------ app settings
SMS_PROVIDER = env('SMS_PROVIDER', 'disabled')  # disabled | console | msg91
MSG91_AUTH_KEY = env('MSG91_AUTH_KEY', '')
MSG91_TEMPLATE_ID = env('MSG91_TEMPLATE_ID', '')
SMS_DONATION_RECEIPTS = env_bool('SMS_DONATION_RECEIPTS', False)
SMS_MAX_ATTEMPTS = 5
DUPLICATE_WINDOW_SECONDS = int(env('DUPLICATE_WINDOW_SECONDS', '60'))
BACKUP_S3_BUCKET = env('BACKUP_S3_BUCKET', '')
BACKUP_S3_PREFIX = env('BACKUP_S3_PREFIX', 'trustledger')
BACKUP_KMS_KEY_ID = env('BACKUP_KMS_KEY_ID', '')
BACKUP_RETENTION_DAYS = int(env('BACKUP_RETENTION_DAYS', '35'))
BACKUP_MAX_AGE_HOURS = 26
ALERT_EMAILS = env_list('ALERT_EMAILS')
EMAIL_BACKEND = env('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', '')
EMAIL_PORT = int(env('EMAIL_PORT', '587'))
EMAIL_HOST_USER = env('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', '')
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', 'no-reply@trustledger.local')

# ----------------------------------------------------------------- logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'json': {'()': 'apps.core.logging.JsonFormatter'}},
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'json'}},
    'root': {'handlers': ['console'], 'level': env('LOG_LEVEL', 'INFO')},
}
