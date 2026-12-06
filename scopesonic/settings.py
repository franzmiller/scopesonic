"""Where saved settings live, including those from before renames."""
from PySide6 import QtCore

from . import SETTINGS_APP, SETTINGS_ORG

# Earlier product names, newest first.
LEGACY_NAMES = (("sound-scope", "sound-scope"), ("VoltScope", "VoltScope"))
# Earlier key names, as {old: new}. These also apply inside instance groups.
RENAMED_KEYS = {"skin": "mode"}


def open_settings(slot):
    """Open the settings for an instance slot.

    The first instance uses the top level. Additional instances keep their own group,
    so several widgets can each remember their own mode and position.
    """
    settings = QtCore.QSettings(SETTINGS_ORG, SETTINGS_APP)
    if slot:
        settings.beginGroup(f"instance{slot}")
    return settings


def migrate_legacy_settings(legacy=None, current=None):
    """Bring older saved settings up to date. Returns True if an earlier name was moved.

    Existing current settings always win, so this can't overwrite newer choices.
    """
    if legacy is None:
        legacy = [QtCore.QSettings(org, app) for org, app in LEGACY_NAMES]
    if current is None:
        current = QtCore.QSettings(SETTINGS_ORG, SETTINGS_APP)
    moved = _move_from_earlier_name(legacy, current)
    _rename_keys(current)
    return moved


def _move_from_earlier_name(legacy, current):
    if current.allKeys():
        return False
    source = next((settings for settings in legacy if settings.allKeys()), None)
    if source is None:
        return False
    for key in source.allKeys():
        current.setValue(key, source.value(key))
    current.sync()
    if current.status() != QtCore.QSettings.Status.NoError:
        return False  # Keep the old settings if the copy may not have been saved.
    source.clear()
    source.sync()
    return True


def _rename_keys(settings):
    for key in settings.allKeys():
        group, _, name = key.rpartition("/")
        if name not in RENAMED_KEYS:
            continue
        new_key = f"{group}/{RENAMED_KEYS[name]}" if group else RENAMED_KEYS[name]
        if not settings.contains(new_key):
            settings.setValue(new_key, settings.value(key))
        settings.remove(key)
    settings.sync()
