"""Central configuration for the Scentience -> G1 "Sommelier" demo.

Channel names, classifier tuning, robot reaction parameters, and the
developer credentials all live here. Anything sensitive or environment
specific can be overridden with an environment variable so nothing has to
be edited in code for a different rig.
"""

from __future__ import annotations

import os

# --------------------------------------------------------------------------- #
# Scentience credentials / connection
# --------------------------------------------------------------------------- #
# Provided by the vendor for this demo. Used verbatim; override via env if the
# rig changes. (These are developer keys for a loaned device, not production
# secrets.)
API_KEY: str = os.environ.get("SCENTIENCE_API_KEY", "569a9954-b87f-474r-888b-11hy7ea5167c")
CHAR_UUID: str = os.environ.get("SCENTIENCE_CHAR_UUID", "569a9954-a66t-490c-92cb-24wk5ea9947x")

# Default device to target. None -> auto-discover the first device in range.
DEFAULT_DEVICE_UID: str | None = os.environ.get("SCENTIENCE_DEVICE_UID") or None

# Network interface that routes to the G1 (passed to ChannelFactoryInitialize).
# e.g. "eth0". None lets the SDK auto-determine.
DEFAULT_IFACE: str | None = os.environ.get("G1_IFACE") or None

# --------------------------------------------------------------------------- #
# Reading schema
# --------------------------------------------------------------------------- #
# Canonical, fixed order for the gas-array channels. Readings are sparse
# (a channel key is present only when non-zero), so any vector/feature work
# must project onto this ordering with explicit zero-fill (see schema.py).
CHEMICAL_CHANNELS: tuple[str, ...] = (
    "CO2", "NH3", "NO", "NO2", "CO", "C2H5OH",
    "H2", "CH4", "C3H8", "C4H10", "H2S", "HCHO", "SO2", "VOC",
)

ENV_CHANNELS: tuple[str, ...] = (
    "ENV_temperatureC", "ENV_humidity", "ENV_pressureHpa",
)

# Non-data fields that identify / timestamp a reading.
META_FIELDS: tuple[str, ...] = ("UID", "TIMESTAMP")

# --------------------------------------------------------------------------- #
# Classifier tuning (rule-based)
# --------------------------------------------------------------------------- #
# Per-channel "scale" used to normalize a baseline-relative delta into roughly
# 0..1+ before scoring. These are first-pass guesses; tune from captured data
# (see capture.py + the README calibration step).
CHANNEL_SCALE: dict[str, float] = {
    "CO2": 200.0, "NH3": 5.0, "NO": 5.0, "NO2": 5.0, "CO": 10.0,
    "C2H5OH": 30.0, "H2": 10.0, "CH4": 50.0, "C3H8": 20.0, "C4H10": 20.0,
    "H2S": 2.0, "HCHO": 2.0, "SO2": 2.0, "VOC": 50.0,
}

# Aroma reference "profiles": the expected *shape* of the normalized
# positive-delta vector for each aroma (channels left out are zero).
# Classification is by cosine similarity to these shapes, so what matters is the
# relative pattern across channels, not absolute magnitude — this separates
# e.g. coffee (VOC *and* CO2) from citrus (VOC alone) where a weighted sum
# can't. TUNE these against real captured samples for the actual sensor.
AROMA_PROFILES: dict[str, dict[str, float]] = {
    "alcohol": {"C2H5OH": 1.5, "VOC": 0.4},
    "coffee":  {"VOC": 2.5, "CO2": 1.0},
    "citrus":  {"VOC": 1.0},
    "foul":    {"H2S": 1.0, "NH3": 0.8, "HCHO": 0.5, "SO2": 0.5},
}

# Minimum cosine similarity to the best-matching profile to emit a label.
MIN_COSINE: float = 0.6
# Minimum L2 magnitude of the normalized positive-delta vector. Below this the
# air is effectively clean (ambient noise) -> "unknown".
MIN_MAGNITUDE: float = 0.5

# --------------------------------------------------------------------------- #
# Demo loop behaviour
# --------------------------------------------------------------------------- #
BASELINE_SECONDS: float = 8.0      # ambient calibration window at startup
STABLE_SAMPLES: int = 3            # consecutive same-label samples before reacting
REACT_COOLDOWN_SECONDS: float = 6.0  # min gap between reactions for the same label

# --------------------------------------------------------------------------- #
# Robot audio defaults
# --------------------------------------------------------------------------- #
TTS_SPEAKER_ID: int = int(os.environ.get("G1_TTS_SPEAKER_ID", "0"))
TTS_VOLUME: int = int(os.environ.get("G1_TTS_VOLUME", "85"))
