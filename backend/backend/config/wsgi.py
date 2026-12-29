import os
import sys
from pathlib import Path

# Dossier contenant settings.py
CONFIG_DIR = Path(__file__).resolve().parent

# Ajouter les dossiers contenant config et apps au chemin Python
DJANGO_ROOT = CONFIG_DIR.parent
PROJECT_ROOT = DJANGO_ROOT.parent.parent

for path in (PROJECT_ROOT, DJANGO_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

# Configuration Django
os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "config.settings"
)

from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
