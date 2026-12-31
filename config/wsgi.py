"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/
"""

import os

from django.conf import settings
from django.core.wsgi import get_wsgi_application

from backups.common import hold_application_lock

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()

if settings.PRODUCTION:
    # Obnova ze zálohy podle tohoto zámku pozná, že aplikace ještě běží.
    # Proměnná ho drží po celou dobu života procesu.
    application_lock = hold_application_lock(settings.BACKUP_WORK_DIR)
