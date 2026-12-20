"""Desktop oscilloscope widget for the sound card's output.

Product naming lives here so a rename only needs to touch one place in the code.
The official name is all lowercase: scopesonic.
"""

# pyqtgraph must be imported before anything imports numpy. With numpy first, Qt crashed
# (segfault) in the tests on Python 3.14 with PySide6 6.12.1 and numpy 2.5.5. The app
# already imports pyqtgraph first; this keeps that true for test discovery, which imports
# this package before anything else. Importing only PySide6's QtCore here wasn't enough.
import pyqtgraph  # noqa: F401

__version__ = "3.6.0"

APP_NAME = "scopesonic"
# QSettings identity. Changing these orphans users' saved settings unless they are
# migrated; see settings.py.
SETTINGS_ORG = "scopesonic"
SETTINGS_APP = "scopesonic"
# Used for per-instance lock file names.
APP_ID = "scopesonic"
