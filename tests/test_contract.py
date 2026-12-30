"""Tests for the input checks: good data passes, bad data raises ValueError."""

import copy
import json
import math
from pathlib import Path

import pytest

from trm_controller import contract

EXAMPLES = Path(__file__).parent.parent / "examples"


def make_result():
    return {
        "version": 1,
        "angles_deg": [-90 + i * 0.5 for i in range(361)],
        "pattern_db": [-60.0] * 361,
        "targets": [{"range_m": 1500, "angle_deg": 30.0}],
        "modules": [{"id": i, "temp_c": 45, "status": "ok"} for i in range(16)],
    }


def good(name):
    """Return a fresh, correct copy of one of the four data formats."""
    if name == "result":
        return make_result()
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


CHECKS = {
    "settings": contract.check_settings,
    "scene": contract.check_scene,
    "result": contract.check_result,
    "corrections": contract.check_corrections,
}


def set_at(data, path, value):
    """Change one value deep inside data. path is a list of keys, e.g. ["modules", 3, "id"]."""
    for key in path[:-1]:
        data = data[key]
    data[path[-1]] = value


def all_fields(data, path=()):
    """List the path of every field in the first entry of every list, and every field outside lists."""
    paths = []
    if isinstance(data, dict):
        for key, value in data.items():
            paths.append((*path, key))
            paths += all_fields(value, (*path, key))
    elif isinstance(data, list) and data:
        paths += all_fields(data[0], (*path, 0))
    return paths


# --- Good input ---


@pytest.mark.parametrize("name", CHECKS)
def test_good_data_passes_and_is_not_changed(name):
    data = good(name)
    before = copy.deepcopy(data)
    CHECKS[name](data)
    assert data == before


GOOD_EDGES = [
    ("settings", ["mode"], "tx"),
    ("settings", ["modules", 0, "phase_code"], 63),
    ("settings", ["modules", 0, "atten_code"], 31),
    ("settings", ["modules", 0, "enabled"], False),
    ("scene", ["targets"], []),
    ("scene", ["targets"], [{"range_m": 1000, "angle_deg": -60, "snr_db": -5.5}] * 5),
    ("scene", ["targets", 0, "range_m"], 14000),
    ("scene", ["targets", 0, "angle_deg"], 60),
    ("scene", ["modules", 0, "temp_c"], 0),
    ("scene", ["modules", 0, "temp_c"], 150),
    ("scene", ["modules", 0, "phase_error_deg"], -20.5),
    ("result", ["targets"], []),
    ("result", ["modules", 0, "status"], "drift"),
    ("result", ["modules", 0, "status"], "dead"),
    ("corrections", ["modules", 0, "phase_offset"], -32),
    ("corrections", ["modules", 0, "phase_offset"], 31),
    ("corrections", ["modules", 0, "atten_offset"], 31),
]


@pytest.mark.parametrize("name, path, value", GOOD_EDGES)
def test_values_on_the_limit_pass(name, path, value):
    data = good(name)
    set_at(data, path, value)
    CHECKS[name](data)


# --- Bad input ---


@pytest.mark.parametrize(
    "name, path", [(name, path) for name in CHECKS for path in all_fields(good(name))]
)
def test_every_missing_field_is_refused(name, path):
    data = good(name)
    parent = data
    for key in path[:-1]:
        parent = parent[key]
    del parent[path[-1]]
    with pytest.raises(ValueError, match=f"missing the field '{path[-1]}'"):
        CHECKS[name](data)


BAD_VALUES = [
    ("settings", ["version"], 2),
    ("settings", ["version"], True),
    ("settings", ["mode"], "TX"),
    ("settings", ["mode"], None),
    ("settings", ["modules"], "not a list"),
    ("settings", ["modules", 2], "not a dictionary"),
    ("settings", ["modules", 3, "id"], 4),
    ("settings", ["modules", 3, "phase_code"], -1),
    ("settings", ["modules", 3, "phase_code"], 64),
    ("settings", ["modules", 3, "phase_code"], 16.0),
    ("settings", ["modules", 3, "phase_code"], True),
    ("settings", ["modules", 3, "atten_code"], -1),
    ("settings", ["modules", 3, "atten_code"], 32),
    ("settings", ["modules", 3, "enabled"], 1),
    ("scene", ["seed"], 1.5),
    ("scene", ["targets"], None),
    ("scene", ["targets"], [{"range_m": 1500, "angle_deg": 0, "snr_db": 20}] * 6),
    ("scene", ["targets", 0, "range_m"], 999),
    ("scene", ["targets", 0, "range_m"], 14001),
    ("scene", ["targets", 0, "angle_deg"], -60.1),
    ("scene", ["targets", 0, "angle_deg"], 60.1),
    ("scene", ["targets", 0, "snr_db"], math.inf),
    ("scene", ["modules", 3, "temp_c"], -0.1),
    ("scene", ["modules", 3, "temp_c"], 150.1),
    ("scene", ["modules", 3, "temp_c"], "45"),
    ("scene", ["modules", 3, "phase_error_deg"], math.nan),
    ("scene", ["modules", 3, "gain_error_db"], None),
    ("scene", ["modules", 3, "dead"], 0),
    ("result", ["angles_deg", 5], 0),
    ("result", ["angles_deg"], [0.0] * 360),
    ("result", ["pattern_db"], [0.0] * 362),
    ("result", ["pattern_db", 5], -60.1),
    ("result", ["pattern_db", 5], math.nan),
    ("result", ["targets", 0, "range_m"], "far"),
    ("result", ["modules", 3, "status"], "hot"),
    ("corrections", ["modules", 3, "phase_offset"], -33),
    ("corrections", ["modules", 3, "phase_offset"], 32),
    ("corrections", ["modules", 3, "atten_offset"], -1),
    ("corrections", ["modules", 3, "atten_offset"], 32),
]


@pytest.mark.parametrize("name, path, value", BAD_VALUES)
def test_bad_value_is_refused_and_named(name, path, value):
    data = good(name)
    set_at(data, path, value)
    with pytest.raises(ValueError) as error:
        CHECKS[name](data)
    # The message must point at the field that is wrong.
    wrong_field = [key for key in path if isinstance(key, str)][-1]
    assert wrong_field in str(error.value)


@pytest.mark.parametrize("name", CHECKS)
def test_wrong_module_count_is_refused(name):
    data = good(name)
    data["modules"].pop()
    with pytest.raises(ValueError, match="must have 16 entries, got 15"):
        CHECKS[name](data)


@pytest.mark.parametrize("name", CHECKS)
def test_not_a_dictionary_is_refused(name):
    with pytest.raises(ValueError, match="must be a dictionary"):
        CHECKS[name](None)


# --- Function inputs ---


def test_good_temps_pass():
    contract.check_temps([0, 150, 84.9] + [45] * 13)


@pytest.mark.parametrize("temps", [[45] * 15, [45] * 17, None, [45] * 15 + [151], [math.nan] + [45] * 15])
def test_bad_temps_are_refused(temps):
    with pytest.raises(ValueError, match="temps_c"):
        contract.check_temps(temps)


@pytest.mark.parametrize("angle, mode", [(0, "rx"), (-60, "tx"), (60.0, "rx")])
def test_good_steer_inputs_pass(angle, mode):
    contract.check_steer_inputs(angle, mode)


@pytest.mark.parametrize("angle, mode", [(60.5, "rx"), (-61, "rx"), ("30", "rx"), (math.nan, "rx"), (30, "off")])
def test_bad_steer_inputs_are_refused(angle, mode):
    with pytest.raises(ValueError):
        contract.check_steer_inputs(angle, mode)
