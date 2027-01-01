"""The web API behind the dashboard.

Only the inputs are stored: angle, mode, scene and corrections. Every answer
comes from running the full chain on them:

    steer -> add corrections -> apply (real Verilog) -> simulate
"""

import json
from threading import Lock
from typing import Any

from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend import engine_adapter
from trm_controller import apply
from trm_controller.contract import ATTEN_CODE_MAX, NUM_MODULES, PHASE_CODE_MAX, VERSION, check_scene

CHANGEABLE = ("dead", "temp_c", "phase_error_deg", "gain_error_db")


def default_inputs():
    """The start: default scene from the contract, 0 degrees, rx, no corrections."""
    return {
        "angle_deg": 0,
        "mode": "rx",
        "scene": {
            "version": VERSION,
            "seed": 1,
            "targets": [{"range_m": 1500, "angle_deg": 30, "snr_db": 20}],
            "modules": [
                {"id": n, "temp_c": 45, "phase_error_deg": 0, "gain_error_db": 0, "dead": False}
                for n in range(NUM_MODULES)
            ],
        },
        "corrections": None,
    }


app = FastAPI(title="TRM control app")
inputs = default_inputs()
lock = Lock()  # one change at a time, so two quick clicks cannot mix


# --- Routes ---


@app.get("/api/state")
def get_state():
    return run_chain(inputs)


@app.post("/api/steer")
def post_steer(angle_deg: Any = Body(), mode: Any = Body()):
    with lock:
        return change(angle_deg=angle_deg, mode=mode)


@app.post("/api/scene")
def post_scene(scene: dict = Body()):
    with lock:
        return change(scene=scene)


@app.post("/api/modules/{module_id}")
def post_module(module_id: int, changes: dict = Body()):
    if not 0 <= module_id < NUM_MODULES:
        raise ValueError(f"module id must be 0 to {NUM_MODULES - 1}, got {module_id}")
    if not changes or not set(changes) <= set(CHANGEABLE):
        raise ValueError(f"send one or more of {', '.join(CHANGEABLE)}, got {', '.join(changes) or 'nothing'}")
    with lock:
        scene = inputs["scene"]
        modules = [{**m, **changes} if m["id"] == module_id else m for m in scene["modules"]]
        return change(scene={**scene, "modules": modules})


@app.post("/api/calibrate")
def post_calibrate():
    with lock:
        return change(corrections=engine_adapter.calibrate(inputs["scene"]))


@app.post("/api/reset")
def post_reset():
    with lock:
        return change(**default_inputs())


# --- The chain ---


def change(**changes):
    """Run the chain with some inputs changed. Keep them only if it all worked."""
    global inputs
    new_inputs = {**inputs, **changes}
    state = run_chain(new_inputs)
    json.dumps(state, allow_nan=False)  # refuses NaN hidden in extra fields, which JSON cannot send
    inputs = new_inputs
    return state


def run_chain(chain_inputs):
    """Run the chain from contract section 4. Return everything the dashboard needs."""
    scene = chain_inputs["scene"]
    corrections = chain_inputs["corrections"]
    check_scene(scene)
    asked = engine_adapter.steer(chain_inputs["angle_deg"], chain_inputs["mode"])

    pattern_before_db = None
    if corrections:
        # The same beam without corrections, for the faint "before" line.
        _, before = apply_and_simulate(asked, scene)
        pattern_before_db = before["pattern_db"]
        asked = add_corrections(asked, corrections)
    settings, result = apply_and_simulate(asked, scene)

    return {
        "fake_engine": engine_adapter.USING_FAKE_ENGINE,
        **chain_inputs,
        "settings": settings,
        "result": result,
        "pattern_before_db": pattern_before_db,
    }


def apply_and_simulate(asked, scene):
    settings = apply(asked, [module["temp_c"] for module in scene["modules"]])
    return settings, engine_adapter.simulate(settings, scene)


def add_corrections(settings, corrections):
    """Add the offsets to the codes, as contract section 2 says."""
    modules = [
        {
            **module,
            "phase_code": (module["phase_code"] + fix["phase_offset"]) % (PHASE_CODE_MAX + 1),
            "atten_code": min(ATTEN_CODE_MAX, module["atten_code"] + fix["atten_offset"]),
        }
        for module, fix in zip(settings["modules"], corrections["modules"])
    ]
    return {**settings, "modules": modules}


# --- Errors: always {"detail": "one clear sentence"} ---


@app.exception_handler(ValueError)
def wrong_input(request: Request, error: ValueError):
    return JSONResponse({"detail": str(error)}, status_code=422)


@app.exception_handler(RequestValidationError)
def wrong_request(request: Request, error: RequestValidationError):
    """FastAPI's own checks, such as a missing field or a body that is not JSON."""
    problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]
    return JSONResponse({"detail": "; ".join(problems)}, status_code=422)


@app.exception_handler(RuntimeError)
def server_problem(request: Request, error: RuntimeError):
    """Not the user's fault, for example when the Verilog program is not built."""
    return JSONResponse({"detail": str(error)}, status_code=500)
