"""Entry point for ``python -m scopesonic``.

Uses an absolute import so PyInstaller can also build from this file as a script.
"""
import sys

from scopesonic.app import main

if __name__ == "__main__":
    sys.exit(main())
