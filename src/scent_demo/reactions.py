"""Map an aroma label to how the robot reacts: words, LED color, gesture.

Arm action names match the G1 ``action_map`` exposed by
``unitree_sdk2py.g1.arm.g1_arm_action_client`` (e.g. "heart", "reject",
"clap", "high five"). ``arm_action=None`` means no gesture.
"""

from __future__ import annotations

from dataclasses import dataclass

from .classifier import UNKNOWN


@dataclass(frozen=True)
class Reaction:
    label: str
    speech: str
    led_rgb: tuple[int, int, int]
    arm_action: str | None = None


REACTIONS: dict[str, Reaction] = {
    "alcohol": Reaction(
        label="alcohol",
        speech="Ah, a fine wine. Notes of ethanol and good decisions.",
        led_rgb=(160, 32, 240),  # purple
        arm_action="heart",
    ),
    "coffee": Reaction(
        label="coffee",
        speech="Mmm, fresh coffee. Now that will wake me up.",
        led_rgb=(150, 75, 0),  # amber/brown
        arm_action="clap",
    ),
    "citrus": Reaction(
        label="citrus",
        speech="Something bright and fruity. Citrus, maybe?",
        led_rgb=(0, 200, 60),  # green
        arm_action="heart",
    ),
    "foul": Reaction(
        label="foul",
        speech="Ugh! What is that smell? Please, take it away!",
        led_rgb=(220, 0, 0),  # red
        arm_action="reject",
    ),
    UNKNOWN: Reaction(
        label=UNKNOWN,
        speech="Hmm, I cannot quite place that one.",
        led_rgb=(40, 40, 40),  # dim neutral
        arm_action=None,
    ),
}


def reaction_for(label: str) -> Reaction:
    return REACTIONS.get(label, REACTIONS[UNKNOWN])
