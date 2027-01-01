"""Tests for the web routes, with the fake engine and the real Verilog."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import record_dashboard_state
from fastapi.testclient import TestClient

from backend import engine_adapter, main
from trm_controller import bridge
from trm_controller.contract import check_corrections, check_result, check_scene, check_settings

pytestmark = pytest.mark.usefixtures("verilog_program")

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.fixture
def client():
    client = TestClient(main.app)
    assert client.post("/api/reset").status_code == 200
    return client


def post(client, path, body=None):
    """Send a change that must work. Return the new state."""
    response = client.post(path, json=body)
    assert response.status_code == 200, response.text
    state = response.json()
    assert client.get("/api/state").json() == state  # the change was kept
    return state


def codes(state):
    return [module["phase_code"] for module in state["settings"]["modules"]]


def off(state):
    return [module["id"] for module in state["settings"]["modules"] if not module["enabled"]]


def example(name):
    return json.loads((EXAMPLES / name).read_text())


# --- Each route ---


def test_state_at_the_start(client):
    state = client.get("/api/state").json()
    assert state["fake_engine"] is True
    assert (state["angle_deg"], state["mode"]) == (0, "rx")
    assert state["scene"] == example("scene.json")
    assert state["corrections"] is None
    assert state["pattern_before_db"] is None
    assert codes(state) == [0] * 16
    assert off(state) == []
    assert max(state["result"]["pattern_db"]) == 0
    check_scene(state["scene"])
    check_settings(state["settings"])
    check_result(state["result"])


def test_steer(client):
    state = post(client, "/api/steer", {"angle_deg": 30, "mode": "rx"})
    assert state["settings"] == example("settings.json")
    assert state["result"]["targets"] == [{"range_m": 1500, "angle_deg": 30}]

    state = post(client, "/api/steer", {"angle_deg": -30, "mode": "tx"})
    assert (state["angle_deg"], state["mode"]) == (-30, "tx")
    assert state["settings"]["mode"] == "tx"
    assert codes(state) == [0, 48, 32, 16] * 4
    assert state["result"]["targets"] == []


def test_scene(client):
    scene = example("scene.json")
    scene["targets"] = [{"range_m": 9000, "angle_deg": -2, "snr_db": 10}]
    scene["modules"][7]["dead"] = True
    state = post(client, "/api/scene", scene)
    assert state["scene"] == scene
    assert state["result"]["targets"] == [{"range_m": 9000, "angle_deg": 0}]
    assert state["result"]["modules"][7]["status"] == "dead"


def test_modules(client):
    post(client, "/api/modules/4", {"dead": True})
    post(client, "/api/modules/5", {"phase_error_deg": 40})
    state = post(client, "/api/modules/5", {"gain_error_db": 2, "temp_c": 60})

    # Changes add up, and only the named fields of the named modules change.
    expected = example("scene.json")["modules"]
    expected[4]["dead"] = True
    expected[5].update(phase_error_deg=40, gain_error_db=2, temp_c=60)
    assert state["scene"]["modules"] == expected
    statuses = [module["status"] for module in state["result"]["modules"]]
    assert statuses == ["ok"] * 4 + ["dead", "drift"] + ["ok"] * 10


@pytest.mark.parametrize("temp, expected", [(84.9, []), (85, [3]), (90, [3])])
def test_the_real_verilog_switches_a_hot_module_off(client, temp, expected):
    state = post(client, "/api/modules/3", {"temp_c": temp})
    assert off(state) == expected
    assert state["result"]["modules"][3] == {"id": 3, "temp_c": temp, "status": "ok"}
    assert (max(state["result"]["pattern_db"]) < 0) == bool(expected)

    state = post(client, "/api/modules/3", {"temp_c": 45})
    assert off(state) == []


def test_calibrate(client):
    post(client, "/api/steer", {"angle_deg": 30, "mode": "rx"})
    post(client, "/api/modules/2", {"phase_error_deg": 45})
    worse = post(client, "/api/modules/9", {"phase_error_deg": -90})
    better = post(client, "/api/calibrate")

    check_corrections(better["corrections"])
    expected = [0, 16, 32, 48] * 4
    expected[2] -= 8  # 45 degrees is 8 steps of 5.625
    expected[9] += 16
    assert codes(better) == expected
    assert max(worse["result"]["pattern_db"]) < -0.5
    assert max(better["result"]["pattern_db"]) == 0
    assert better["pattern_before_db"] == worse["result"]["pattern_db"]

    # The corrections stay in use, and the "before" line follows the new angle.
    moved = post(client, "/api/steer", {"angle_deg": -30, "mode": "rx"})
    assert moved["corrections"] == better["corrections"]
    assert max(moved["result"]["pattern_db"]) == 0
    before = moved["pattern_before_db"]
    assert moved["result"]["angles_deg"][before.index(max(before))] == -30
    assert max(before) < -0.5


def test_reset(client):
    start = client.get("/api/state").json()
    post(client, "/api/steer", {"angle_deg": 45, "mode": "tx"})
    post(client, "/api/modules/0", {"dead": True, "phase_error_deg": 40})
    changed = post(client, "/api/calibrate")
    assert changed != start
    assert post(client, "/api/reset") == start


def test_final_demo(client):
    """The demo from CONTEXT.md section 8, with the fake engine."""
    state = post(client, "/api/steer", {"angle_deg": 30, "mode": "rx"})
    assert state["result"]["targets"] == [{"range_m": 1500, "angle_deg": 30}]
    peaks = [max(state["result"]["pattern_db"])]

    for n in (1, 6, 13):
        post(client, f"/api/modules/{n}", {"phase_error_deg": 60})
    for n in (4, 11):
        state = post(client, f"/api/modules/{n}", {"dead": True})
    peaks.append(max(state["result"]["pattern_db"]))

    state = post(client, "/api/calibrate")
    peaks.append(max(state["result"]["pattern_db"]))
    assert peaks[1] < peaks[2] < peaks[0]  # drift is repaired, dead modules are not

    state = post(client, "/api/modules/8", {"temp_c": 90})
    assert off(state) == [8]


def test_changes_at_the_same_moment_are_all_kept(client):
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda n: client.post(f"/api/modules/{n}", json={"dead": True}), range(16)))
    assert all(module["dead"] for module in client.get("/api/state").json()["scene"]["modules"])


def test_corrections_follow_the_contract():
    """Phase codes wrap around at 64, attenuator codes stop at 31."""
    settings = example("settings.json")
    corrections = example("corrections.json")
    settings["modules"][3].update(phase_code=60, atten_code=5)
    corrections["modules"][3].update(phase_offset=10, atten_offset=3)
    settings["modules"][4].update(phase_code=2, atten_code=30)
    corrections["modules"][4].update(phase_offset=-10, atten_offset=9)

    fixed = main.add_corrections(settings, corrections)["modules"]
    assert (fixed[3]["phase_code"], fixed[3]["atten_code"]) == (6, 8)
    assert (fixed[4]["phase_code"], fixed[4]["atten_code"]) == (56, 31)
    assert fixed[5] == settings["modules"][5]


# --- Errors ---

SCENE = example("scene.json")

WRONG = [
    ("steer", {"angle_deg": 61, "mode": "rx"}, "angle_deg must be at most 60"),
    ("steer", {"angle_deg": "30", "mode": "rx"}, "angle_deg must be a number"),
    ("steer", {"angle_deg": True, "mode": "rx"}, "angle_deg must be a number"),
    ("steer", {"angle_deg": 30, "mode": "off"}, "mode must be one of"),
    ("steer", {"angle_deg": 30}, "mode: Field required"),
    ("steer", [], "body"),
    ("scene", {}, "missing the field"),
    ("scene", {**SCENE, "targets": SCENE["targets"] * 6}, "at most 5"),
    ("scene", {**SCENE, "modules": SCENE["modules"][:15]}, "must have 16 entries"),
    ("scene", [1, 2], "body"),
    ("modules/3", {"temp_c": 151}, "scene.modules[3].temp_c must be at most 150"),
    ("modules/3", {"dead": 1}, "must be true or false"),
    ("modules/3", {"tmep_c": 90}, "tmep_c"),
    ("modules/3", {"id": 4}, "send one or more of"),
    ("modules/3", {}, "nothing"),
    ("modules/16", {"dead": True}, "module id must be 0 to 15"),
    ("modules/-1", {"dead": True}, "module id must be 0 to 15"),
    ("modules/x", {"dead": True}, "module_id"),
]


@pytest.mark.parametrize("path, body, message", WRONG)
def test_wrong_input_gives_422_and_changes_nothing(client, path, body, message):
    before = post(client, "/api/steer", {"angle_deg": 20, "mode": "rx"})
    response = client.post(f"/api/{path}", json=body)
    assert response.status_code == 422
    assert message in response.json()["detail"]
    assert client.get("/api/state").json() == before


@pytest.mark.parametrize(
    "path, text",
    [
        ("steer", "not json"),
        ("steer", '{"angle_deg": NaN, "mode": "rx"}'),
        ("scene", json.dumps({**SCENE, "note": float("nan")})),  # an extra field, which the checks allow
    ],
)
def test_text_that_is_not_proper_json_gives_422(client, path, text):
    before = client.get("/api/state").json()
    response = client.post(f"/api/{path}", content=text, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert client.get("/api/state").json() == before


def test_missing_verilog_program_gives_500_and_changes_nothing(client, monkeypatch, tmp_path):
    before = client.get("/api/state").json()
    with monkeypatch.context() as patch:
        patch.setattr(bridge, "PROGRAM", tmp_path / "missing")
        response = client.post("/api/steer", json={"angle_deg": 30, "mode": "rx"})
    assert response.status_code == 500
    assert "make -C sim" in response.json()["detail"]
    assert client.get("/api/state").json() == before


def test_an_engine_fault_is_not_blamed_on_the_user(client, monkeypatch):
    monkeypatch.setattr(engine_adapter.engine, "simulate", lambda settings, scene: {"version": 1})
    response = client.get("/api/state")
    assert response.status_code == 500
    assert "simulate() broke the contract" in response.json()["detail"]


# --- The dashboard ---


def test_saved_answer_for_the_dashboard_tests_is_up_to_date():
    saved = json.loads(record_dashboard_state.FILE.read_text())
    now = record_dashboard_state.demo_state()
    # Another computer may round the last decimals of the beam differently.
    for state in (saved, now):
        state["result"]["pattern_db"] = [round(db, 6) for db in state["result"]["pattern_db"]]
        state["pattern_before_db"] = [round(db, 6) for db in state["pattern_before_db"]]
    assert now == saved
