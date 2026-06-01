"""scent_demo — give the Unitree G1 a sense of smell via a Scentience sensor.

The "Sommelier" demo: stream olfaction readings over BLE, classify the aroma,
and have the robot react with speech, an LED colour, and an expressive gesture.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = [
    "config",
    "schema",
    "sensor",
    "classifier",
    "reactions",
    "robot",
]
