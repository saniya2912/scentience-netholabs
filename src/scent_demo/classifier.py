"""Aroma classification.

Two implementations behind one interface (the "hybrid" decision):

* ``RuleBasedClassifier`` — transparent, works today on baseline-relative
  channel deltas. This is what the demo runs.
* ``ColipClassifier`` — same interface, embeds the reading with ``scn.ColipModel``
  and matches against reference scent embeddings. Stubbed until the vendor's
  vision-stripped model + the 138-dim ``olf_vec`` spec land. Swap it in without
  touching the demo loop.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Protocol

from . import config, schema

UNKNOWN = "unknown"


def _norm(vec: dict[str, float]) -> float:
    return math.sqrt(sum(v * v for v in vec.values()))


def _cosine(vec: dict[str, float], profile: dict[str, float]) -> float:
    """Cosine similarity between a reading vector and a (sparse) profile.

    Channels absent from ``profile`` contribute 0. Returns 0 if either side has
    zero magnitude.
    """
    dot = sum(profile[ch] * vec.get(ch, 0.0) for ch in profile)
    denom = _norm(vec) * math.sqrt(sum(v * v for v in profile.values()))
    return dot / denom if denom else 0.0


@dataclass
class AromaResult:
    """Outcome of classifying one reading."""

    label: str
    confidence: float
    scores: dict[str, float] = field(default_factory=dict)
    deltas: dict[str, float] = field(default_factory=dict)


class AromaClassifier(Protocol):
    """Anything that turns a reading dict into an :class:`AromaResult`."""

    def classify(self, reading: dict) -> AromaResult: ...


class BaselineCalibrator:
    """Accumulates ambient readings into a per-device baseline (channel means).

    Keyed by device UID so a multi-device array each gets its own baseline.
    """

    def __init__(self) -> None:
        self._sums: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        self._counts: dict[str, int] = defaultdict(int)

    def add(self, reading: dict) -> None:
        uid = str(reading.get("UID", ""))
        chem = schema.chemical_dict(reading)
        for ch, val in chem.items():
            self._sums[uid][ch] += val
        self._counts[uid] += 1

    def baseline_for(self, uid: str) -> dict[str, float]:
        n = self._counts.get(uid, 0)
        if n == 0:
            return {ch: 0.0 for ch in config.CHEMICAL_CHANNELS}
        sums = self._sums[uid]
        return {ch: sums.get(ch, 0.0) / n for ch in config.CHEMICAL_CHANNELS}

    @property
    def n_samples(self) -> int:
        return sum(self._counts.values())


class RuleBasedClassifier:
    """Matches the shape of baseline-relative deltas to per-aroma profiles.

    Each channel's positive excursion ``max(reading - baseline, 0)`` is
    normalized by a per-channel scale, giving a vector over the canonical
    channels. The label is the profile with the highest **cosine similarity**
    to that vector — so the *pattern* across channels decides, not raw
    magnitude. This separates aromas that share a dominant channel (coffee and
    citrus both raise VOC, but only coffee also raises CO2).

    A reading is ``unknown`` if the vector's magnitude is below
    ``min_magnitude`` (clean air) or no profile clears ``min_cosine``.
    """

    def __init__(
        self,
        profiles: dict[str, dict[str, float]] | None = None,
        scale: dict[str, float] | None = None,
        min_cosine: float | None = None,
        min_magnitude: float | None = None,
    ) -> None:
        self.profiles = profiles if profiles is not None else config.AROMA_PROFILES
        self.scale = scale if scale is not None else config.CHANNEL_SCALE
        self.min_cosine = config.MIN_COSINE if min_cosine is None else min_cosine
        self.min_magnitude = config.MIN_MAGNITUDE if min_magnitude is None else min_magnitude
        self._baselines: dict[str, dict[str, float]] = {}

    def set_baseline(self, calibrator: BaselineCalibrator) -> None:
        """Adopt baselines from a calibrator (one per device UID)."""
        # Materialise for every UID the calibrator has seen.
        self._baselines = {
            uid: calibrator.baseline_for(uid) for uid in calibrator._counts  # noqa: SLF001
        }

    def set_baseline_for(self, uid: str, baseline: dict[str, float]) -> None:
        self._baselines[uid] = dict(baseline)

    def classify(self, reading: dict) -> AromaResult:
        uid = str(reading.get("UID", ""))
        baseline = self._baselines.get(uid, {})
        deltas = schema.delta_dict(reading, baseline)

        # Normalized positive excursion per channel.
        vec = {ch: max(deltas[ch], 0.0) / self.scale.get(ch, 1.0) for ch in deltas}
        magnitude = _norm(vec)

        scores = {label: _cosine(vec, profile) for label, profile in self.profiles.items()}

        if magnitude < self.min_magnitude or not scores:
            return AromaResult(UNKNOWN, 0.0, scores, deltas)

        best = max(scores, key=scores.__getitem__)
        best_score = scores[best]
        if best_score < self.min_cosine:
            return AromaResult(UNKNOWN, best_score, scores, deltas)
        return AromaResult(best, best_score, scores, deltas)


class ColipClassifier:
    """COLIP-embedding classifier — placeholder for the hybrid swap.

    Intended flow once dependencies land:
      1. Build the 138-dim ``olf_vec`` from the reading (needs the vendor's
         channel->dimension spec — NOT the naive sorted-keys approach, which
         doesn't match the trained input).
      2. ``embedding = scn.ColipModel.embed_numpy(image, olf_vec)`` (or the
         olfaction-only variant the vendor is publishing).
      3. Nearest-neighbour against labelled reference scent embeddings.

    Requires the ``scentience[models]`` extra (torch/torchvision). Kept lazy so
    importing this module never drags in torch.
    """

    OLF_DIM = 138

    def __init__(self, variant: str = "colip-small-base", device: str = "cpu") -> None:
        self.variant = variant
        self.device = device
        self._model = None  # lazy

    def _ensure_model(self):
        if self._model is None:
            import scentience as scn  # noqa: PLC0415  (lazy: avoids torch import)

            self._model = scn.ColipModel.from_pretrained(self.variant, device=self.device)
        return self._model

    def build_olf_vec(self, reading: dict) -> list[float]:
        """Map a reading onto the 138-dim olfactory descriptor.

        BLOCKED: the canonical channel->dimension mapping must come from the
        vendor. Until then this raises rather than silently producing a vector
        that won't align with the trained model.
        """
        raise NotImplementedError(
            "138-dim olf_vec mapping is not yet defined — awaiting vendor spec "
            "for the olfaction-only COLIP model."
        )

    def classify(self, reading: dict) -> AromaResult:  # pragma: no cover - stub
        raise NotImplementedError(
            "ColipClassifier is stubbed pending the vision-stripped model and "
            "the 138-dim olf_vec spec. Use RuleBasedClassifier for now."
        )
