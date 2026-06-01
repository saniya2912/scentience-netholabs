# scent-demo — "The Sommelier"

Give a Unitree **G1 humanoid** a sense of smell. A **Scentience** BLE olfaction
sensor streams chemical-channel readings; the robot **classifies the aroma** and
**reacts** — speaking a comment, flashing an LED colour, and performing an
expressive arm gesture.

This first version focuses on the core loop **get sensor data → classify →
robot reacts** (no "sniff" arm choreography yet). It distinguishes four classes:
**coffee, alcohol/wine, citrus/fruit,** and **something foul**.

## How it works

```
Scentience sensor ──BLE──▶ sensor.py ──▶ classifier.py ──▶ reactions.py ──▶ robot.py ──▶ G1
                                          (baseline-relative,   (label →        (Audio + Arm
                                           cosine match)         speech/LED/      clients)
                                                                 gesture)
```

- **`schema.py`** projects the *sparse* reading dict (channels present only when
  non-zero) onto a canonical, zero-filled channel order.
- **`classifier.py`** classifies by **cosine similarity** of the
  baseline-relative, normalized channel deltas to per-aroma reference profiles
  (`RuleBasedClassifier`, used now). `ColipClassifier` is a stub behind the same
  interface for the future COLIP-embedding swap (the "hybrid" plan).
- **`demo.py`** calibrates an ambient baseline, then streams, classifies, and
  uses a **debounce/cooldown gate** so the robot reacts on a *stable, new* aroma
  rather than every packet. Readings cross from the BLE thread to the main
  thread via a queue.

## Environment

All project libraries live in a **project-local venv** at `.venv/`.

`unitree_sdk2py` + `cyclonedds` are reused from the pre-built `unitree_teleop`
conda env via `--system-site-packages` (rebuilding `cyclonedds` from pip is
painful), while everything we add (`scentience`, `bleak`, later `torch`)
installs **locally into `.venv/`**.

Recreate from scratch:

```bash
/home/cat/miniconda3/envs/unitree_teleop/bin/python -m venv --system-site-packages .venv
.venv/bin/pip install -e ".[dev]"      # add ".[models]" later for the COLIP path
```

Credentials default to the loaned-device keys in `config.py`; override with
`SCENTIENCE_API_KEY` / `SCENTIENCE_CHAR_UUID` / `SCENTIENCE_DEVICE_UID` /
`G1_IFACE` env vars.

## Run it

```bash
# Offline — synthetic sensor + printed reactions (no hardware):
.venv/bin/python -m scent_demo.demo --sim-sensor --mock-robot --baseline-seconds 2 --duration 20

# Tests:
.venv/bin/python -m pytest -q

# Real sensor, printed reactions (tune thresholds against real smells):
.venv/bin/python -m scent_demo.demo --mock-robot --device-uid A00022

# Full demo on the G1 (needs the robot network interface):
.venv/bin/python -m scent_demo.demo --iface <iface> --device-uid A00022
```

## Calibration workflow (real sensor)

Gas-array channels are relative and the 14-channel discrimination needs tuning
against the actual objects. Capture labelled data first, then set thresholds:

```bash
.venv/bin/python -m scent_demo.capture --scan                 # confirm device + UID
.venv/bin/python -m scent_demo.capture --label ambient --seconds 20
.venv/bin/python -m scent_demo.capture --label coffee  --seconds 20
.venv/bin/python -m scent_demo.capture --label wine    --seconds 20
# ...inspect which channels move, then tune AROMA_PROFILES / CHANNEL_SCALE in config.py
```

## Known limitations / next steps

- **English TTS unconfirmed.** The only G1 audio example is Chinese. `robot.say()`
  tries `TtsMaker` first and falls back to `PlayStream` with externally
  synthesized PCM (wire up `tts_pcm_fn`) if needed. Verify on hardware.
- **G1 firmware ≥ v1.3.0** required for the audio/LED service.
- **Coffee vs. citrus** can overlap on a gas-array sensor — cosine shape-matching
  helps (coffee = VOC+CO₂, citrus = VOC alone), but tune from captured data.
- **COLIP path** (`ColipClassifier`) is stubbed pending the vendor's
  vision-stripped model and the 138-dim `olf_vec` channel mapping.
- **Multi-device** is plumbed (per-UID baselines, `--device-uids`) but untested
  against the multi-device firmware.
```
