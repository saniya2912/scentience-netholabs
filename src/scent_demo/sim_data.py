"""Synthetic readings for offline dev/tests (``--sim-sensor`` and pytest).

Values are illustrative, not vendor-calibrated — they exist so the classifier,
gate, reactions, and demo loop can be exercised without hardware. Ambient
readings establish a baseline; aroma bursts add the channel excursions each
profile keys on.
"""

from __future__ import annotations

from .sensor import Reading, make_baseline_reading

UID = "SIMULATED"


def ambient() -> Reading:
    return make_baseline_reading(UID, CO2=420.0, VOC=12.0)


def coffee() -> Reading:
    return make_baseline_reading(UID, CO2=650.0, VOC=160.0)


def wine() -> Reading:
    return make_baseline_reading(UID, CO2=460.0, VOC=40.0, C2H5OH=45.0)


def citrus() -> Reading:
    return make_baseline_reading(UID, CO2=430.0, VOC=70.0)


def foul() -> Reading:
    return make_baseline_reading(UID, CO2=440.0, H2S=6.0, NH3=12.0, HCHO=3.0)


def demo_sequence() -> list[Reading]:
    """Ambient baseline, then each aroma in bursts separated by clean air."""
    seq: list[Reading] = []
    seq += [ambient()] * 10           # baseline window
    for aroma in (coffee, wine, citrus, foul):
        seq += [aroma()] * 6
        seq += [ambient()] * 6
    return seq
