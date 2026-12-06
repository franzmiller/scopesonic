"""Desktop oscilloscope widget for the sound card's output.

Product naming lives here so a rename only needs to touch one place in the code.
The official name is lowercase with a dash: sound-scope. Only the Python package
uses sound_scope, because import names can't contain a dash.
"""

__version__ = "3.1.0"

APP_NAME = "sound-scope"
# QSettings identity. Changing these orphans users' saved settings unless they are
# migrated; see settings.py.
SETTINGS_ORG = "sound-scope"
SETTINGS_APP = "sound-scope"
# Used for per-instance lock file names.
APP_ID = "sound-scope"
