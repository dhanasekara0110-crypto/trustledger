from django.apps import AppConfig
from django.db.models.signals import post_migrate


class CoreConfig(AppConfig):
    name = 'apps.core'
    label = 'core'

    def ready(self):
        from .db_guards import install_guards

        post_migrate.connect(install_guards, dispatch_uid='tl-install-db-guards')
