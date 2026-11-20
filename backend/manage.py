#!/usr/bin/env python

import os
import sys
from pathlib import Path


def main():
    project_root = Path(__file__).resolve().parent.parent
    django_root = Path(__file__).resolve().parent / "backend"
    for path in (project_root, django_root):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))

    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE",
        "config.settings"
    )

    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()