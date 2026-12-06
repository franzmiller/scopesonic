"""Where saved settings live, including those from before the rename."""
from PySide6 import QtCore

from . import SETTINGS_APP, SETTINGS_ORG

LEGACY_ORG = "VoltScope"
LEGACY_APP = "VoltScope"


def open_settings(slot):
    """Open the settings for an instance slot.

    The first instance uses the top level. Additional instances keep their own group,
    so several widgets can each remember their own skin and position.
    """
    settings = QtCore.QSettings(SETTINGS_ORG, SETTINGS_APP)
    if slot:
        settings.beginGroup(f"instance{slot}")
    return settings


def migrate_legacy_settings(legacy=None, current=None):
    """Move settings saved under the old product name, once. Returns True if it did.

    Existing current settings always win, so this can't overwrite newer choices.
    """
    legacy = legacy or QtCore.QSettings(LEGACY_ORG, LEGACY_APP)
    current = current or QtCore.QSettings(SETTINGS_ORG, SETTINGS_APP)
    keys = legacy.allKeys()
    if not keys or current.allKeys():
        return False
    for key in keys:
        current.setValue(key, legacy.value(key))
    current.sync()
    if current.status() != QtCore.QSettings.Status.NoError:
        return False  # Keep the old settings if the copy may not have been saved.
    legacy.clear()
    legacy.sync()
    return True
