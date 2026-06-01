# Setup

Step-by-step setup for the scent-demo ("Sommelier") project. For what it does
and how to run it, see [README.md](README.md).

## 1. Prerequisites

### Hardware
- A **Scentience** olfaction device (BLE) + a developer API key & characteristic UUID.
- A **Bluetooth 4.0+** adapter on the host running this code.
- A **Unitree G1** humanoid on **firmware ≥ v1.3.0** (required for the audio/LED service).
- A network route from the host to the G1 (Ethernet/Wi-Fi). You need the **interface
  name** (e.g. `eth0`) — it's passed to `ChannelFactoryInitialize`.

> The host must reach **both** the sensor (BLE) and the robot (network) at once — typically
> the G1's onboard computer, or a laptop on the robot network with a BLE dongle.

### Software
- The `unitree_teleop` conda env at `/home/cat/miniconda3/envs/unitree_teleop`
  (Python 3.10) with `unitree_sdk2py` + `cyclonedds` already installed. This project's
  venv reuses those via `--system-site-packages`.

## 2. Create the project-local environment

All libraries live inside the project (`.venv/`), not the global/conda env.

```bash
cd /home/cat/Projects/scentience-netholabs

# venv based on the conda Python so it inherits the prebuilt unitree_sdk2py + cyclonedds
/home/cat/miniconda3/envs/unitree_teleop/bin/python -m venv --system-site-packages .venv

# install this package + dev tools locally into .venv
.venv/bin/pip install -e ".[dev]"
```

Why `--system-site-packages`: `cyclonedds` is painful to build from pip, and it's already
built in the conda env. The venv reuses `unitree_sdk2py` + `cyclonedds` from there, while
everything we add (`scentience`, `bleak`, and later `torch` for COLIP) installs into `.venv/`.

### Optional: COLIP embedding models (future)

Not needed for the current demo. When the vendor ships the olfaction-only model:

```bash
.venv/bin/pip install -e ".[models]"   # pulls torch / torchvision / transformers
```

## 3. Configure credentials

Defaults for the loaned device are baked into `src/scent_demo/config.py`. Override per-rig
with environment variables (nothing in code needs editing):

```bash
export SCENTIENCE_API_KEY="<key>"
export SCENTIENCE_CHAR_UUID="<char-uuid>"
export SCENTIENCE_DEVICE_UID="A00022"   # optional; omit to auto-discover the first device
export G1_IFACE="eth0"                  # network interface to the G1
```

## 4. Verify the install (no hardware needed)

```bash
# all modules import
.venv/bin/python -c "import scent_demo, scent_demo.demo; print('imports OK')"

# unit tests
.venv/bin/python -m pytest -q

# full pipeline against synthetic data + a mock robot
.venv/bin/python -m scent_demo.demo --sim-sensor --mock-robot --baseline-seconds 2 --duration 20
```

Expect 13 passing tests and printed reactions (LED / gesture / speech) for each aroma.

## 5. Bring up the hardware

```bash
# a) confirm the sensor is visible and note its UID (the "name" column)
.venv/bin/python -m scent_demo.capture --scan

# b) confirm the robot can speak + react (mock sensor, real robot)
#    edit/extend as needed — or just run the demo with --sim-sensor and a real robot:
.venv/bin/python -m scent_demo.demo --sim-sensor --iface eth0

# c) real sensor, printed reactions — use this to tune thresholds (see README calibration)
.venv/bin/python -m scent_demo.demo --mock-robot --device-uid A00022

# d) full demo
.venv/bin/python -m scent_demo.demo --iface eth0 --device-uid A00022
```

## 6. Troubleshooting

| Symptom | Likely cause / fix |
| --- | --- |
| `ModuleNotFoundError: unitree_sdk2py` | venv not created with `--system-site-packages`, or conda env missing. Recreate per step 2. |
| `ModuleNotFoundError: torchvision` | Only hit if you touch `ColipModel`. Install `.[models]` — not needed for the demo. |
| No devices from `--scan` | BLE adapter off/missing, device not powered/in range, or wrong host. |
| Robot silent but LED/gesture work | Built-in TTS may be Chinese-only. Wire a `tts_pcm_fn` into `G1Robot` for the `PlayStream` fallback. Confirm firmware ≥ v1.3.0. |
| `channel factory init error` | Wrong/`None` `--iface`, or no network route to the G1. |
| Everything classifies as `unknown` | Baseline captured during non-clean air, or thresholds untuned. Recalibrate with clean air; tune `config.py` from captured data. |
| Coffee read as citrus (or vice-versa) | Expected on a gas-array sensor; tune `AROMA_PROFILES` / `CHANNEL_SCALE` from real captures. |
