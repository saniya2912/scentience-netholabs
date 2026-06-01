from scent_demo.classifier import UNKNOWN
from scent_demo.demo import ReactionGate


def test_requires_stable_streak():
    gate = ReactionGate(stable_samples=3, cooldown=5.0)
    assert gate.update("coffee", now=0.0) is None
    assert gate.update("coffee", now=0.1) is None
    assert gate.update("coffee", now=0.2) == "coffee"  # 3rd consecutive fires


def test_same_label_held_off_until_cooldown():
    gate = ReactionGate(stable_samples=1, cooldown=5.0)
    assert gate.update("coffee", now=0.0) == "coffee"
    assert gate.update("coffee", now=1.0) is None       # within cooldown
    assert gate.update("coffee", now=6.0) == "coffee"   # cooldown elapsed


def test_new_label_fires_immediately():
    gate = ReactionGate(stable_samples=1, cooldown=10.0)
    assert gate.update("coffee", now=0.0) == "coffee"
    assert gate.update("foul", now=0.5) == "foul"       # different label, no wait


def test_clean_gap_rearms_same_label():
    gate = ReactionGate(stable_samples=2, cooldown=100.0)
    assert gate.update("coffee", now=0.0) is None
    assert gate.update("coffee", now=0.1) == "coffee"
    # sustained unknown re-arms
    gate.update(UNKNOWN, now=1.0)
    gate.update(UNKNOWN, now=1.1)
    assert gate.update("coffee", now=2.0) is None
    assert gate.update("coffee", now=2.1) == "coffee"   # fires again despite cooldown
