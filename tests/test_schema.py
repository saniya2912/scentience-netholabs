from scent_demo import config, schema


def test_chemical_vector_order_and_zero_fill():
    reading = {"UID": "A", "VOC": 50.0, "C2H5OH": 10.0}
    vec = schema.chemical_vector(reading)
    assert len(vec) == len(config.CHEMICAL_CHANNELS)
    idx = config.CHEMICAL_CHANNELS.index("VOC")
    assert vec[idx] == 50.0
    # CO2 absent -> zero-filled
    assert vec[config.CHEMICAL_CHANNELS.index("CO2")] == 0.0


def test_chemical_dict_coerces_strings():
    reading = {"CO2": "420", "VOC": None}
    d = schema.chemical_dict(reading)
    assert d["CO2"] == 420.0
    assert d["VOC"] == 0.0


def test_delta_dict_subtracts_baseline():
    reading = {"VOC": 100.0, "CO2": 500.0}
    baseline = {"VOC": 10.0, "CO2": 400.0}
    d = schema.delta_dict(reading, baseline)
    assert d["VOC"] == 90.0
    assert d["CO2"] == 100.0
