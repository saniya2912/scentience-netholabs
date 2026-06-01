"""G1 actuation: speech, LED, expressive gesture.

``G1Robot`` wraps the Unitree SDK clients (Audio + Loco + Arm). ``MockRobot``
prints what it would do, so the full demo runs without a robot present.

Speech tries the on-board ``TtsMaker`` first. If that fails (e.g. the built-in
voice turns out to be Chinese-only) and a ``tts_pcm_fn`` is supplied, we fall
back to streaming externally synthesized PCM via ``PlayStream`` — guaranteeing
English regardless of the built-in voice.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Protocol

from . import config
from .reactions import Reaction

log = logging.getLogger(__name__)

# External-TTS hook: text -> 16-bit PCM bytes (mono) at the robot's expected
# rate. Wire one up (pyttsx3/espeak/cloud) if the built-in voice can't do English.
TtsPcmFn = Callable[[str], bytes]


class Robot(Protocol):
    def connect(self) -> None: ...
    def say(self, text: str) -> None: ...
    def set_led(self, rgb: tuple[int, int, int]) -> None: ...
    def do_action(self, action: str) -> None: ...
    def react(self, reaction: Reaction) -> None: ...
    def close(self) -> None: ...


class G1Robot:
    """Real G1 via unitree_sdk2py. Imports the SDK lazily."""

    def __init__(
        self,
        iface: str | None = config.DEFAULT_IFACE,
        speaker_id: int = config.TTS_SPEAKER_ID,
        volume: int = config.TTS_VOLUME,
        tts_pcm_fn: TtsPcmFn | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.iface = iface
        self.speaker_id = speaker_id
        self.volume = volume
        self.tts_pcm_fn = tts_pcm_fn
        self.timeout = timeout
        self._audio = None
        self._loco = None
        self._arm = None
        self._action_map: dict[str, int] = {}

    def connect(self) -> None:
        from unitree_sdk2py.core.channel import ChannelFactoryInitialize  # noqa: PLC0415
        from unitree_sdk2py.g1.arm.g1_arm_action_client import (  # noqa: PLC0415
            G1ArmActionClient,
            action_map,
        )
        from unitree_sdk2py.g1.audio.g1_audio_client import AudioClient  # noqa: PLC0415
        from unitree_sdk2py.g1.loco.g1_loco_client import LocoClient  # noqa: PLC0415

        ChannelFactoryInitialize(0, self.iface)

        self._audio = AudioClient()
        self._audio.SetTimeout(self.timeout)
        self._audio.Init()
        self._audio.SetVolume(self.volume)

        self._loco = LocoClient()
        self._loco.SetTimeout(self.timeout)
        self._loco.Init()

        self._arm = G1ArmActionClient()
        self._arm.SetTimeout(self.timeout)
        self._arm.Init()
        self._action_map = dict(action_map)

        log.info("G1 connected (iface=%s); %d arm actions available", self.iface, len(self._action_map))

    def say(self, text: str) -> None:
        code = self._audio.TtsMaker(text, self.speaker_id)
        if code != 0:
            log.warning("TtsMaker returned code %s for %r", code, text)
            self._say_fallback(text)

    def _say_fallback(self, text: str) -> None:
        if self.tts_pcm_fn is None:
            log.error("No TTS fallback configured; speech dropped: %r", text)
            return
        pcm = self.tts_pcm_fn(text)
        self._audio.PlayStream("scent_demo", "tts", pcm)

    def set_led(self, rgb: tuple[int, int, int]) -> None:
        r, g, b = rgb
        self._audio.LedControl(int(r), int(g), int(b))

    def do_action(self, action: str) -> None:
        action_id = self._action_map.get(action)
        if action_id is None:
            log.warning("Unknown arm action %r; skipping", action)
            return
        self._arm.ExecuteAction(action_id)

    def react(self, reaction: Reaction) -> None:
        self.set_led(reaction.led_rgb)
        if reaction.arm_action:
            self.do_action(reaction.arm_action)
        self.say(reaction.speech)

    def close(self) -> None:
        # Return arm to a neutral pose and dim the LED if connected.
        try:
            if self._arm is not None and "release arm" in self._action_map:
                self._arm.ExecuteAction(self._action_map["release arm"])
            if self._audio is not None:
                self._audio.LedControl(0, 0, 0)
        except Exception:  # noqa: BLE001 - best-effort cleanup
            log.debug("cleanup error", exc_info=True)


class MockRobot:
    """Prints reactions; used for dev/testing without a robot."""

    def __init__(self, **_: object) -> None:
        pass

    def connect(self) -> None:
        print("[robot] (mock) connected")

    def say(self, text: str) -> None:
        print(f'[robot] 🔊 "{text}"')

    def set_led(self, rgb: tuple[int, int, int]) -> None:
        print(f"[robot] 💡 LED rgb={rgb}")

    def do_action(self, action: str) -> None:
        print(f"[robot] 🤖 action={action}")

    def react(self, reaction: Reaction) -> None:
        self.set_led(reaction.led_rgb)
        if reaction.arm_action:
            self.do_action(reaction.arm_action)
        self.say(reaction.speech)

    def close(self) -> None:
        print("[robot] (mock) closed")
