"""Canonical projection of sparse Scentience readings.

A reading dict only carries a chemical channel when its value is non-zero, and
the set of present keys varies packet to packet. Everything downstream
(classifier, future COLIP olf_vec, CSV export) needs a stable, ordered,
zero-filled view. This module is the single place that mapping lives.
"""

from __future__ import annotations

from collections.abc import Iterable

from . import config


def chemical_vector(reading: dict, channels: Iterable[str] = config.CHEMICAL_CHANNELS) -> list[float]:
    """Project a sparse reading onto the canonical chemical-channel order.

    Missing channels are zero-filled. Values are coerced to float.
    """
    return [_as_float(reading.get(ch, 0.0)) for ch in channels]


def chemical_dict(reading: dict, channels: Iterable[str] = config.CHEMICAL_CHANNELS) -> dict[str, float]:
    """Same projection as :func:`chemical_vector` but keyed by channel name."""
    return {ch: _as_float(reading.get(ch, 0.0)) for ch in channels}


def delta_dict(reading: dict, baseline: dict[str, float]) -> dict[str, float]:
    """Baseline-relative chemical deltas, keyed by channel.

    Gas-array channels drift and have a non-zero ambient floor, so the
    classifier works on (reading - baseline), not raw values.
    """
    cur = chemical_dict(reading)
    return {ch: cur[ch] - float(baseline.get(ch, 0.0)) for ch in cur}


def _as_float(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
