"""Tests run without a display or sound hardware."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
