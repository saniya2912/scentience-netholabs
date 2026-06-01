"""Data-capture / calibration tool.

Two modes:
  * ``--scan``            list visible BLE devices (confirm the device + UID).
  * ``--label <name>``    record a labelled session to a CSV for threshold tuning.

The calibration workflow: record ambient, then record each aroma
(``--label coffee``, ``--label wine``, ...), inspect which channels move, and
set thresholds in ``config.AROMA_PROFILES`` / ``CHANNEL_SCALE`` accordingly.
"""

from __future__ import annotations

import argparse
import queue
import time

from . import config, schema
from .sensor import BleSensorSource


def scan(timeout: float) -> None:
    print(f"Scanning for {timeout:.0f}s...")
    devices = BleSensorSource.scan(timeout=timeout)
    if not devices:
        print("No devices found.")
        return
    print(f"{'name':<20} {'address':<20} rssi")
    for d in devices:
        print(f"{str(d.get('name','')):<20} {str(d.get('address','')):<20} {d.get('rssi','')}")


def record(args: argparse.Namespace) -> None:
    sensor = BleSensorSource(
        api_key=args.api_key,
        char_uuid=args.char_uuid,
        device_uid=args.device_uid,
    )
    q: "queue.Queue[dict]" = queue.Queue()
    sensor.connect()
    sensor.stream(q.put)
    print(f"Recording label={args.label!r} for {args.seconds:.0f}s — present the source now.")
    deadline = time.monotonic() + args.seconds
    n = 0
    try:
        while time.monotonic() < deadline:
            try:
                reading = q.get(timeout=0.5)
            except queue.Empty:
                continue
            n += 1
            chem = schema.chemical_dict(reading)
            hot = {k: round(v, 2) for k, v in chem.items() if v}
            print(f"  [{n}] {reading.get('UID','?')} {hot}")
    except KeyboardInterrupt:
        pass
    finally:
        sensor.stop_stream()
        path = args.out or f"data/{args.label}_{time.strftime('%Y%m%d_%H%M%S')}.csv"
        sensor.export_csv(path)
        sensor.close()
        print(f"Saved {n} readings to {path}")


def main() -> None:
    p = argparse.ArgumentParser(description="Scentience capture / calibration tool")
    p.add_argument("--scan", action="store_true", help="list visible BLE devices and exit")
    p.add_argument("--timeout", type=float, default=10.0, help="scan timeout (s)")
    p.add_argument("--label", default=None, help="label for a recording session")
    p.add_argument("--seconds", type=float, default=20.0, help="recording duration (s)")
    p.add_argument("--out", default=None, help="output CSV path")
    p.add_argument("--device-uid", default=config.DEFAULT_DEVICE_UID)
    p.add_argument("--api-key", default=config.API_KEY)
    p.add_argument("--char-uuid", default=config.CHAR_UUID)
    args = p.parse_args()

    if args.scan:
        scan(args.timeout)
    elif args.label:
        record(args)
    else:
        p.error("specify --scan or --label <name>")


if __name__ == "__main__":
    main()
