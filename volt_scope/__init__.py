"""Desktop oscilloscope widget for the sound card's output.

Product naming lives here so a rename only needs to touch one place in the code.
"""

__version__ = "3.0.1"

APP_NAME = "Volt Scope"
# QSettings identity. Changing these orphans users' saved settings unless they are migrated.
SETTINGS_ORG = "VoltScope"
SETTINGS_APP = "VoltScope"
# Used for per-instance lock file names.
APP_ID = "volt-scope"
