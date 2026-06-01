"""Sensor sources.

``BleSensorSource`` wraps the real ``scn.ScentienceDevice``. ``SimSensorSource``
replays/synthesizes readings so the classifier, reactions, and demo loop can be
developed and unit-tested without the rig. Both satisfy the same ``SensorSource``
interface, so the demo doesn't care which one it's driving.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterable, Sequence
from typing import Protocol

from . import config

Reading = dict
SampleCallback = Callable[[Reading], None]


class SensorSource(Protocol):
    def connect(self) -> None: ...
    def sample(self) -> Reading | list[Reading]: ...
    def stream(self, callback: SampleCallback) -> None: ...
    def stop_stream(self) -> None: ...
    def close(self) -> None: ...
    def export_csv(self, path: str) -> None: ...
    def export_json(self, path: str) -> None: ...


class BleSensorSource:
    """Thin wrapper over ``scn.ScentienceDevice`` (BLE).

    Imports ``scentience`` lazily so unit tests that only touch the simulator
    don't require the package/BLE stack.
    """

    def __init__(
        self,
        api_key: str = config.API_KEY,
        char_uuid: str = config.CHAR_UUID,
        device_uid: str | None = config.DEFAULT_DEVICE_UID,
        device_uids: Sequence[str] | None = None,
    ) -> None:
        self.api_key = api_key
        self.char_uuid = char_uuid
        self.device_uid = device_uid
        self.device_uids = list(device_uids) if device_uids else None
        self._device = None

    @staticmethod
    def scan(timeout: float = 10.0) -> list[dict]:
        import scentience as scn  # noqa: PLC0415

        return scn.ScentienceDevice.scan_devices(timeout=timeout)

    def connect(self) -> None:
        import scentience as scn  # noqa: PLC0415

        self._device = scn.ScentienceDevice(api_key=self.api_key)
        if self.device_uids:
            self._device.connect_ble(char_uuid=self.char_uuid, device_uids=self.device_uids)
        else:
            self._device.connect_ble(char_uuid=self.char_uuid, device_uid=self.device_uid)

    def sample(self) -> Reading | list[Reading]:
        return self._device.sample_ble()

    def stream(self, callback: SampleCallback) -> None:
        # Runs on the SDK's BLE thread; the demo marshals to its own thread.
        self._device.stream_ble(callback=callback)

    def stop_stream(self) -> None:
        if self._device is not None:
            self._device.stop_stream()

    def close(self) -> None:
        if self._device is not None:
            self._device.disconnect()

    def export_csv(self, path: str) -> None:
        self._device.export_csv(path)

    def export_json(self, path: str) -> None:
        self._device.export_json(path)


class SimSensorSource:
    """Replays a fixed list of readings (or loops it) on a background thread.

    Useful for offline development and tests. ``interval`` controls the
    streaming cadence in seconds.
    """

    def __init__(
        self,
        readings: Iterable[Reading],
        interval: float = 0.2,
        loop: bool = True,
    ) -> None:
        self._readings: list[Reading] = list(readings)
        self.interval = interval
        self.loop = loop
        self._idx = 0
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._log: list[Reading] = []

    def connect(self) -> None:  # nothing to do
        self._idx = 0

    def _next(self) -> Reading:
        if not self._readings:
            return {}
        r = self._readings[self._idx % len(self._readings)]
        self._idx += 1
        self._log.append(r)
        return dict(r)

    def sample(self) -> Reading:
        return self._next()

    def stream(self, callback: SampleCallback) -> None:
        self._stop.clear()

        def run() -> None:
            while not self._stop.is_set():
                if not self.loop and self._idx >= len(self._readings):
                    break
                callback(self._next())
                self._stop.wait(self.interval)

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def stop_stream(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def close(self) -> None:
        self.stop_stream()

    def export_csv(self, path: str) -> None:
        _write_csv(self._log, path)

    def export_json(self, path: str) -> None:
        import json

        with open(path, "w") as fh:
            json.dump(self._log, fh, indent=2)


def _write_csv(rows: list[Reading], path: str) -> None:
    """CSV with UID, TIMESTAMP first then remaining fields alphabetically.

    Mirrors the column convention of the real ``scentience`` exporter so
    captured sim data and real data are interchangeable.
    """
    import csv

    keys: set[str] = set()
    for r in rows:
        keys.update(r.keys())
    leading = [k for k in config.META_FIELDS if k in keys]
    rest = sorted(keys - set(leading))
    header = leading + rest
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=header)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in header})


def make_baseline_reading(uid: str = "SIMULATED", **channels: float) -> Reading:
    """Helper for tests/sim: build a reading dict with given channel values."""
    reading: Reading = {"UID": uid, "TIMESTAMP": "1970-01-01T00:00:00Z"}
    reading.update({k: v for k, v in channels.items() if v})
    return reading
