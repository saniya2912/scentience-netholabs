"""Main demo loop: stream -> classify -> react.

Pipeline:
  1. Connect robot + sensor.
  2. Calibrate an ambient baseline for a few seconds (gas channels are relative).
  3. Stream readings; classify each on baseline-relative deltas.
  4. A debounce/cooldown gate decides when a *stable, new* aroma warrants a
     reaction, so the robot doesn't fire on every packet.
  5. On exit, export the captured log.

Readings arrive on the SDK's BLE thread; we hand them to the main thread via a
queue so robot RPC calls never run from the BLE callback thread.
"""

from __future__ import annotations

import argparse
import logging
import queue
import time

from . import config
from .classifier import UNKNOWN, AromaResult, BaselineCalibrator, RuleBasedClassifier
from .reactions import reaction_for
from .robot import G1Robot, MockRobot
from .sensor import BleSensorSource, SimSensorSource

log = logging.getLogger(__name__)


class ReactionGate:
    """Debounce + cooldown so reactions fire on stable, new aromas only.

    ``now`` is injected into :meth:`update` for testability.
    """

    def __init__(
        self,
        stable_samples: int = config.STABLE_SAMPLES,
        cooldown: float = config.REACT_COOLDOWN_SECONDS,
    ) -> None:
        self.stable_samples = stable_samples
        self.cooldown = cooldown
        self._streak_label: str | None = None
        self._streak = 0
        self._unknown_streak = 0
        self._last_label: str | None = None
        self._last_time: float = float("-inf")

    def update(self, label: str, now: float) -> str | None:
        """Return the label to react to, or None."""
        if label == UNKNOWN:
            self._unknown_streak += 1
            self._streak_label, self._streak = None, 0
            # A sustained clean gap re-arms the same aroma for next time.
            if self._unknown_streak >= self.stable_samples:
                self._last_label = None
            return None

        self._unknown_streak = 0
        if label == self._streak_label:
            self._streak += 1
        else:
            self._streak_label, self._streak = label, 1

        if self._streak < self.stable_samples:
            return None

        fresh = label != self._last_label
        cooled = (now - self._last_time) >= self.cooldown
        if fresh or cooled:
            self._last_label, self._last_time = label, now
            return label
        return None


def _build_sensor(args: argparse.Namespace):
    if args.sim_sensor:
        from .sim_data import demo_sequence  # noqa: PLC0415

        return SimSensorSource(demo_sequence(), interval=0.2, loop=True)
    uids = args.device_uids.split(",") if args.device_uids else None
    return BleSensorSource(
        api_key=args.api_key,
        char_uuid=args.char_uuid,
        device_uid=args.device_uid,
        device_uids=uids,
    )


def _build_robot(args: argparse.Namespace):
    if args.mock_robot:
        return MockRobot()
    return G1Robot(iface=args.iface, speaker_id=args.speaker_id)


def run(args: argparse.Namespace) -> None:
    sensor = _build_sensor(args)
    robot = _build_robot(args)
    classifier = RuleBasedClassifier()
    gate = ReactionGate()
    calibrator = BaselineCalibrator()

    q: "queue.Queue[dict]" = queue.Queue()

    robot.connect()
    sensor.connect()
    sensor.stream(q.put)

    try:
        _calibrate(q, calibrator, args.baseline_seconds)
        classifier.set_baseline(calibrator)
        log.info("Baseline set from %d samples. Sniffing...", calibrator.n_samples)
        print("\n--- baseline calibrated, ready to smell ---\n")
        _main_loop(q, classifier, gate, robot, args.duration)
    except KeyboardInterrupt:
        print("\nInterrupted.")
    finally:
        sensor.stop_stream()
        _export(sensor)
        sensor.close()
        robot.close()


def _calibrate(q: "queue.Queue[dict]", calibrator: BaselineCalibrator, seconds: float) -> None:
    print(f"Calibrating ambient baseline for {seconds:.0f}s — keep the air clear...")
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            reading = q.get(timeout=0.5)
        except queue.Empty:
            continue
        calibrator.add(reading)
    if calibrator.n_samples == 0:
        log.warning("No samples during baseline window; using zero baseline.")


def _main_loop(
    q: "queue.Queue[dict]",
    classifier: RuleBasedClassifier,
    gate: ReactionGate,
    robot,
    duration: float | None,
) -> None:
    deadline = (time.monotonic() + duration) if duration else None
    while deadline is None or time.monotonic() < deadline:
        try:
            reading = q.get(timeout=0.5)
        except queue.Empty:
            continue
        result: AromaResult = classifier.classify(reading)
        now = time.monotonic()
        to_react = gate.update(result.label, now)
        if to_react is not None:
            reaction = reaction_for(to_react)
            print(f"[{reading.get('UID','?')}] -> {to_react} (conf {result.confidence:.2f})")
            robot.react(reaction)


def _export(sensor) -> None:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path = f"data/readings_{stamp}.csv"
    try:
        sensor.export_csv(path)
        print(f"Log exported to {path}")
    except Exception:  # noqa: BLE001
        log.debug("export failed", exc_info=True)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Scentience -> G1 Sommelier demo")
    p.add_argument("--iface", default=config.DEFAULT_IFACE, help="network interface to the G1")
    p.add_argument("--device-uid", default=config.DEFAULT_DEVICE_UID, help="single Scentience device UID")
    p.add_argument("--device-uids", default=None, help="comma-separated UIDs for multi-device")
    p.add_argument("--api-key", default=config.API_KEY)
    p.add_argument("--char-uuid", default=config.CHAR_UUID)
    p.add_argument("--speaker-id", type=int, default=config.TTS_SPEAKER_ID)
    p.add_argument("--baseline-seconds", type=float, default=config.BASELINE_SECONDS)
    p.add_argument("--duration", type=float, default=None, help="run for N seconds then stop")
    p.add_argument("--mock-robot", action="store_true", help="print reactions instead of driving the G1")
    p.add_argument("--sim-sensor", action="store_true", help="use synthetic readings instead of BLE")
    p.add_argument("-v", "--verbose", action="store_true")
    return p


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    run(args)


if __name__ == "__main__":
    main()
