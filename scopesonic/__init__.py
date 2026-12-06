"""Desktop oscilloscope widget for the sound card's output.

Product naming lives here so a rename only needs to touch one place in the code.
The official name is all lowercase: scopesonic.
"""

__version__ = "3.2.0"

APP_NAME = "scopesonic"
# QSettings identity. Changing these orphans users' saved settings unless they are
# migrated; see settings.py.
SETTINGS_ORG = "scopesonic"
SETTINGS_APP = "scopesonic"
# Used for per-instance lock file names.
APP_ID = "scopesonic"
