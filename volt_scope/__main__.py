"""Entry point for ``python -m volt_scope``.

Uses an absolute import so PyInstaller can also build from this file as a script.
"""
import sys

from volt_scope.app import main

if __name__ == "__main__":
    sys.exit(main())
