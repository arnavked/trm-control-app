"""Tests for the fake engine and for the adapter around it."""

import ast
import copy
import json
from pathlib import Path

import pytest

from backend import engine_adapter, fake_engine
from backend.fake_engine import calibrate, simulate, steer
from trm_controller.contract import check_corrections, check_result, check_settings

REPO = Path(__file__).parent.parent


@pytest.fixture
def scene():
    return json.loads((REPO / "examples" / "scene.json").read_text())


def codes(settings):
    return [module["phase_code"] for module in settings["modules"]]


def peak(result):
    """Return (angle, dB) of the highest point of the beam."""
    db = max(result["pattern_db"])
    return result["angles_deg"][result["pattern_db"].index(db)], db


# --- steer(): the check values from contract section 5 ---


@pytest.mark.parametrize(
    "angle, expected",
    [
        (30, [0, 16, 32, 48] * 4),
        (-30, [0, 48, 32, 16] * 4),
        (20, [0, 11, 22, 33, 44, 55, 2, 13, 24, 35, 46, 56, 3, 14, 25, 36]),
        (0, [0] * 16),
    ],
)
def test_steer_gives_the_contract_codes(angle, expected):
    settings = steer(angle, "tx")
    check_settings(settings)
    assert codes(settings) == expected
    assert settings["mode"] == "tx"
    assert all(module["enabled"] and module["atten_code"] == 0 for module in settings["modules"])


@pytest.mark.parametrize("angle, mode", [(60.1, "rx"), (-61, "rx"), ("30", "rx"), (None, "rx"), (30, "off")])
def test_steer_refuses_wrong_input(angle, mode):
    with pytest.raises(ValueError):
        steer(angle, mode)


# --- simulate() ---


def test_healthy_beam_is_full_strength_at_every_angle(scene):
    for quarter in range(-240, 241):
        angle = quarter / 4
        result = simulate(steer(angle, "rx"), scene)
        found, db = peak(result)
        assert db == 0, angle
        assert abs(found - angle) <= 0.5, angle


def test_result_follows_the_contract(scene):
    result = simulate(steer(30, "rx"), scene)
    check_result(result)
    assert peak(result) == (30, 0)
    assert min(result["pattern_db"]) == -60


@pytest.mark.parametrize(
    "beam, mode, found",
    [(30, "rx", True), (25, "rx", True), (35, "rx", True), (24.5, "rx", False), (35.5, "rx", False), (30, "tx", False)],
)
def test_target_is_found_within_5_degrees_when_listening(scene, beam, mode, found):
    result = simulate(steer(beam, mode), scene)
    assert result["targets"] == ([{"range_m": 1500, "angle_deg": beam}] if found else [])


@pytest.mark.parametrize(
    "change, status",
    [
        ({}, "ok"),
        ({"phase_error_deg": 15}, "ok"),
        ({"phase_error_deg": 15.1}, "drift"),
        ({"phase_error_deg": -15.1}, "drift"),
        ({"gain_error_db": 1.5}, "ok"),
        ({"gain_error_db": 1.6}, "drift"),
        ({"gain_error_db": -1.6}, "drift"),
        ({"dead": True, "phase_error_deg": 40}, "dead"),
        ({"temp_c": 90}, "ok"),
    ],
)
def test_status(scene, change, status):
    scene["modules"][3].update(change)
    modules = simulate(steer(0, "rx"), scene)["modules"]
    assert modules[3] == {"id": 3, "temp_c": change.get("temp_c", 45), "status": status}
    assert all(module["status"] == "ok" for module in modules if module["id"] != 3)


def test_dead_and_switched_off_modules_weaken_the_beam_equally(scene):
    settings = steer(30, "rx")
    off = copy.deepcopy(settings)
    off["modules"][4]["enabled"] = off["modules"][11]["enabled"] = False
    switched_off = simulate(off, scene)
    assert all(module["status"] == "ok" for module in switched_off["modules"])  # off is not dead

    scene["modules"][4]["dead"] = scene["modules"][11]["dead"] = True
    dead = simulate(settings, scene)
    assert dead["pattern_db"] == switched_off["pattern_db"]
    assert peak(dead) == (30, pytest.approx(-1.16, abs=0.01))


def test_drift_weakens_the_beam(scene):
    for n in (2, 5, 9):
        scene["modules"][n]["phase_error_deg"] = 60
    angle, db = peak(simulate(steer(30, "rx"), scene))
    assert angle == 30
    assert db < -0.5


def test_no_beam_when_nothing_works(scene):
    for module in scene["modules"]:
        module["dead"] = True
    result = simulate(steer(30, "rx"), scene)
    check_result(result)
    assert set(result["pattern_db"]) == {-60}
    assert result["targets"] == []


# --- calibrate() ---


@pytest.mark.parametrize("error", [0, 2, -2, 40, -40, 90, 179, 180, -180, 181, 359, 360, -725.5, 10**400])
def test_calibrate_cancels_phase_errors(scene, error):
    scene["modules"][6]["phase_error_deg"] = error
    corrections = calibrate(scene)
    check_corrections(corrections)
    offset = corrections["modules"][6]["phase_offset"]
    left = (error % 360 + offset * 5.625 + 180) % 360 - 180
    assert abs(left) <= 5.625 / 2
    assert all(m["phase_offset"] == 0 for m in corrections["modules"] if m["id"] != 6)


def test_calibrate_leaves_dead_modules_alone(scene):
    scene["modules"][6].update(phase_error_deg=40, dead=True)
    assert calibrate(scene)["modules"][6] == {"id": 6, "phase_offset": 0, "atten_offset": 0}


# --- Rules for all functions ---


def test_inputs_are_not_changed(scene):
    settings = steer(30, "rx")
    scene["modules"][3]["phase_error_deg"] = 40
    before = copy.deepcopy((settings, scene))
    simulate(settings, scene)
    calibrate(scene)
    assert (settings, scene) == before


def test_wrong_dictionaries_are_refused(scene):
    settings = steer(30, "rx")
    with pytest.raises(ValueError):
        simulate({**settings, "mode": "off"}, scene)
    with pytest.raises(ValueError):
        simulate(settings, {**scene, "modules": []})
    with pytest.raises(ValueError):
        calibrate({**scene, "modules": []})


# --- The adapter ---


@pytest.mark.parametrize("name, args", [("steer", 2), ("simulate", 2), ("calibrate", 1)])
def test_adapter_reports_an_engine_that_breaks_the_contract(monkeypatch, name, args):
    monkeypatch.setattr(fake_engine, name, lambda *_: {"version": 1})
    with pytest.raises(RuntimeError, match=rf"{name}\(\) broke the contract"):
        getattr(engine_adapter, name)(*[None] * args)


def test_only_the_adapter_uses_an_engine():
    users = set()
    for folder in ("backend", "trm_controller"):
        for path in (REPO / folder).glob("**/*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [f"{node.module}.{alias.name}" for alias in node.names]
                if any("fake_engine" in name or "trm_engine" in name for name in names):
                    users.add(path.name)
    assert users == {"engine_adapter.py"}
