"""Tests for apply(), which runs the real Verilog."""

import copy
import json
import random
import subprocess
from pathlib import Path

import pytest

from trm_controller import apply, bridge
from trm_controller.contract import check_settings

EXAMPLES = Path(__file__).parent.parent / "examples"

pytestmark = pytest.mark.usefixtures("verilog_program")


def example_settings():
    return json.loads((EXAMPLES / "settings.json").read_text(encoding="utf-8"))


def temps_with(module, temp_c):
    temps_c = [45] * 16
    temps_c[module] = temp_c
    return temps_c


def random_settings(rng):
    return {
        "version": 1,
        "mode": rng.choice(["tx", "rx"]),
        "modules": [
            {
                "id": n,
                "phase_code": rng.randrange(64),
                "atten_code": rng.randrange(32),
                "enabled": rng.random() < 0.8,
            }
            for n in range(16)
        ],
    }


# --- Check values from contract section 5, plus rounding ---


@pytest.mark.parametrize("mode", ["tx", "rx"])
@pytest.mark.parametrize("temp_c", [85, 85.0, 85.9, 90, 150])
def test_hot_module_3_is_switched_off(mode, temp_c):
    settings = example_settings()
    settings["mode"] = mode
    expected = copy.deepcopy(settings)
    expected["modules"][3]["enabled"] = False
    assert apply(settings, temps_with(3, temp_c)) == expected


@pytest.mark.parametrize("mode", ["tx", "rx"])
@pytest.mark.parametrize("temp_c", [0, 84, 84.9, 84.999])
def test_module_3_below_85_changes_nothing(mode, temp_c):
    settings = example_settings()
    settings["mode"] = mode
    assert apply(settings, temps_with(3, temp_c)) == settings


# --- The rest of the contract ---


def test_random_settings_come_back_as_the_contract_says():
    rng = random.Random(1)
    for _ in range(100):
        settings = random_settings(rng)
        temps_c = [rng.choice([45, 84.9, 85, rng.uniform(0, 150)]) for _ in range(16)]
        settings_before, temps_before = copy.deepcopy(settings), list(temps_c)

        result = apply(settings, temps_c)

        expected = copy.deepcopy(settings)
        for module, temp_c in zip(expected["modules"], temps_c):
            module["enabled"] = module["enabled"] and temp_c < 85
        assert result == expected
        check_settings(result)
        assert (settings, temps_c) == (settings_before, temps_before), "the input was changed"


def test_each_call_starts_from_a_reset():
    settings = example_settings()
    apply(settings, [150] * 16)
    assert apply(settings, [45] * 16) == settings


def test_result_is_a_new_dictionary():
    settings = example_settings()
    result = apply(settings, [45] * 16)
    result["modules"][0]["phase_code"] = 63
    assert settings == example_settings()


def test_nothing_is_printed(capfd):
    apply(example_settings(), [45] * 16)
    assert capfd.readouterr() == ("", "")


def test_wrong_input_is_refused():
    settings = example_settings()
    with pytest.raises(ValueError, match="temps_c must have 16 entries"):
        apply(settings, [45] * 15)
    with pytest.raises(ValueError, match="temps_c"):
        apply(settings, temps_with(3, 151))
    settings["modules"][3]["phase_code"] = 64
    with pytest.raises(ValueError, match="phase_code"):
        apply(settings, [45] * 16)


# --- Problems with the program itself ---


def test_clear_error_if_the_program_is_not_built(monkeypatch, tmp_path):
    monkeypatch.setattr(bridge, "PROGRAM", tmp_path / "missing")
    with pytest.raises(RuntimeError, match="make -C sim"):
        apply(example_settings(), [45] * 16)


@pytest.mark.parametrize(
    "script, message",
    [
        ("echo broken >&2; exit 3", "failed with code 3: broken"),
        ("echo hello", "should print 51 numbers"),
        ("yes 1 | head -51", "wrong state"),
        ("exec sleep 5", "did not finish"),
    ],
)
def test_clear_error_if_the_program_misbehaves(monkeypatch, tmp_path, script, message):
    program = tmp_path / "fake_program"
    program.write_text(f"#!/bin/sh\n{script}\n")
    program.chmod(0o755)
    monkeypatch.setattr(bridge, "PROGRAM", program)
    monkeypatch.setattr(bridge, "TIMEOUT_S", 1)
    with pytest.raises(RuntimeError, match=message):
        apply(example_settings(), [45] * 16)


def test_clear_error_if_the_program_cannot_start(monkeypatch, tmp_path):
    program = tmp_path / "not_a_program"
    program.write_text("this is not a program")
    monkeypatch.setattr(bridge, "PROGRAM", program)
    with pytest.raises(RuntimeError, match="could not be started"):
        apply(example_settings(), [45] * 16)


def test_program_refuses_a_wrong_number_of_inputs():
    result = subprocess.run([bridge.PROGRAM, "1", "2"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "expected 65 numbers, got 2" in result.stderr
