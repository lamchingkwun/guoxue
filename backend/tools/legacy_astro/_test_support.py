"""Shared fixtures for the test suite.

The Swiss Ephemeris oracle (`pyswisseph`) is AGPL and is **never** shipped with
this skill. It is imported here only so the astronomy tests can compare against
it; when it is absent those tests skip rather than fail.

    pip install pyswisseph      # optional, dev only
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
GUIDE = SCRIPTS_DIR / "README.md"
REFERENCES = SCRIPTS_DIR.parents[2] / "knowledge_base" / "astrology_tarot"

sys.path.insert(0, str(SCRIPTS_DIR))

#: Presence check only -- the astronomy tests import the oracle themselves.
HAS_ORACLE = importlib.util.find_spec("swisseph") is not None

requires_oracle = unittest.skipUnless(
    HAS_ORACLE, "pyswisseph not installed (dev-only oracle; AGPL, never vendored)")

#: Worst-case error we tolerate per body over `EPOCHS` (1900-2030), in arcseconds.
#: Pluto's was once 40" -- loose enough to hide a missing aberration term (real
#: error 38.7"). Tightened to 8" once the physics was fixed. The Moon's was 10",
#: which the measured 10.6" would have breached had any test sampled the epoch.
#: Every number here sits just above the *measured* worst case, so a real
#: regression trips it and float noise does not.
TOLERANCE_ARCSEC = {
    "Sun": 5.0, "Moon": 15.0, "Mercury": 5.0, "Venus": 5.0, "Mars": 5.0,
    "Jupiter": 5.0, "Saturn": 5.0, "Uranus": 5.0, "Neptune": 5.0, "Pluto": 8.0,
}

#: Beyond ~2030 the dominant error is not the ephemeris but **DeltaT**, which is
#: an observed quantity nobody can predict. PyMeeus and Swiss Ephemeris
#: extrapolate it differently (~92 s apart by 2090), and that alone moves the
#: Moon ~45". These bounds enforce the accuracy the NOTICE actually claims.
FAR_TOLERANCE_ARCSEC = {
    "Sun": 10.0, "Moon": 95.0, "Mercury": 10.0, "Venus": 10.0, "Mars": 5.0,
    "Jupiter": 5.0, "Saturn": 5.0, "Uranus": 5.0, "Neptune": 10.0, "Pluto": 8.0,
}

#: Epochs spanning the range a birth chart or transit realistically needs.
EPOCHS = (
    datetime(1900, 1, 1, 12, 0, tzinfo=timezone.utc),
    datetime(1950, 3, 3, 7, 0, tzinfo=timezone.utc),
    datetime(1969, 7, 20, 20, 17, tzinfo=timezone.utc),
    datetime(1988, 6, 14, 22, 30, tzinfo=timezone.utc),
    datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc),
    datetime(2026, 7, 10, 0, 0, tzinfo=timezone.utc),
)

#: The far end of the supported window, which no test used to touch.
FAR_EPOCHS = (
    datetime(2050, 4, 15, 12, 0, tzinfo=timezone.utc),
    datetime(2070, 10, 15, 12, 0, tzinfo=timezone.utc),
    datetime(2090, 6, 15, 12, 0, tzinfo=timezone.utc),
    datetime(2098, 1, 15, 12, 0, tzinfo=timezone.utc),
)

PLACES = ((39.9, 116.4), (-33.9, 151.2), (51.5, -0.13), (-1.3, 36.8), (60.2, 24.9))


def run_script(script: str, *args: str) -> subprocess.CompletedProcess:
    """Invoke one of the skill's CLIs exactly as the skill would."""
    return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPTS_DIR / script), *args],
                          capture_output=True, encoding="utf-8")
