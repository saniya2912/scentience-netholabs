import pytest

from scent_demo import sim_data
from scent_demo.classifier import UNKNOWN, BaselineCalibrator, RuleBasedClassifier


@pytest.fixture()
def classifier():
    calib = BaselineCalibrator()
    for _ in range(10):
        calib.add(sim_data.ambient())
    clf = RuleBasedClassifier()
    clf.set_baseline(calib)
    return clf


def test_ambient_is_unknown(classifier):
    assert classifier.classify(sim_data.ambient()).label == UNKNOWN


@pytest.mark.parametrize(
    ("reading_fn", "expected"),
    [
        (sim_data.coffee, "coffee"),
        (sim_data.wine, "alcohol"),
        (sim_data.citrus, "citrus"),
        (sim_data.foul, "foul"),
    ],
)
def test_aromas_classified(classifier, reading_fn, expected):
    result = classifier.classify(reading_fn())
    assert result.label == expected
    assert result.confidence > 0.0


def test_wine_beats_coffee_on_ethanol(classifier):
    # Ethanol should pull wine above coffee even though both raise VOC.
    scores = classifier.classify(sim_data.wine()).scores
    assert scores["alcohol"] > scores["coffee"]
