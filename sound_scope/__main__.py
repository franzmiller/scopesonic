"""Entry point for ``python -m sound_scope``.

Uses an absolute import so PyInstaller can also build from this file as a script.
"""
import sys

from sound_scope.app import main

if __name__ == "__main__":
    sys.exit(main())
