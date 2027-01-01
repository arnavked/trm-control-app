"""A simple stand-in for Person A's trm_engine, used until the merge.

The beam here is a made-up bump, not radar physics. Only steer() uses the real
formula from CONTRACT.md. The bump ignores gain errors and attenuation.
"""

import math

from trm_controller.contract import (
    ANGLE_START_DEG,
    ANGLE_STEP_DEG,
    FREQUENCY_HZ,
    NUM_ANGLES,
    NUM_MODULES,
    PATTERN_MIN_DB,
    PHASE_CODE_MAX,
    PHASE_STEP_DEG,
    SPACING_M,
    SPEED_OF_LIGHT_M_S,
    STEER_MAX_DEG,
    STEER_MIN_DEG,
    VERSION,
    check_scene,
    check_settings,
    check_steer_inputs,
)

ANGLES_DEG = [ANGLE_START_DEG + i * ANGLE_STEP_DEG for i in range(NUM_ANGLES)]
BUMP_DB_PER_DEG2 = 0.3  # how fast the bump falls away from its peak
OUT_OF_STEP_DEG = 20  # normal rounding of codes and angles stays below this
TARGET_WINDOW_DEG = 5

DRIFT_PHASE_DEG = 15
DRIFT_GAIN_DB = 1.5


def steer(angle_deg, mode):
    """Work out the phase code each module needs to point the beam."""
    check_steer_inputs(angle_deg, mode)
    step_deg = _step_deg(angle_deg)
    modules = [
        {
            "id": n,
            "phase_code": round(n * step_deg / PHASE_STEP_DEG) % (PHASE_CODE_MAX + 1),
            "atten_code": 0,
            "enabled": True,
        }
        for n in range(NUM_MODULES)
    ]
    return {"version": VERSION, "mode": mode, "modules": modules}


def simulate(settings, scene):
    """Make up what the radar sees: a bump at the beam angle."""
    check_settings(settings)
    check_scene(scene)

    # The phase of every module that gives a signal, with its error included.
    phases = {
        told["id"]: told["phase_code"] * PHASE_STEP_DEG + real["phase_error_deg"] % 360
        for told, real in zip(settings["modules"], scene["modules"])
        if told["enabled"] and not real["dead"]
    }

    pattern = [PATTERN_MIN_DB] * NUM_ANGLES
    targets = []
    if phases:
        beam_deg = _beam_angle(phases)
        # A module in step with the beam counts fully, one out of step counts half.
        strength = sum(
            0.5 if _out_of_step_by(phase, n, beam_deg) > OUT_OF_STEP_DEG else 1 for n, phase in phases.items()
        )
        peak_db = 20 * math.log10(strength / NUM_MODULES)
        pattern = [max(PATTERN_MIN_DB, peak_db - BUMP_DB_PER_DEG2 * (a - beam_deg) ** 2) for a in ANGLES_DEG]
        if settings["mode"] == "rx":
            targets = [
                {"range_m": target["range_m"], "angle_deg": beam_deg}
                for target in scene["targets"]
                if abs(target["angle_deg"] - beam_deg) <= TARGET_WINDOW_DEG
            ]

    return {
        "version": VERSION,
        "angles_deg": list(ANGLES_DEG),
        "pattern_db": pattern,
        "targets": targets,
        "modules": [
            {"id": module["id"], "temp_c": module["temp_c"], "status": _status(module)}
            for module in scene["modules"]
        ],
    }


def calibrate(scene):
    """Return the phase offsets that cancel the phase errors in the scene."""
    check_scene(scene)
    return {
        "version": VERSION,
        "modules": [
            {
                "id": module["id"],
                "phase_offset": 0 if module["dead"] else _cancel(module["phase_error_deg"]),
                "atten_offset": 0,
            }
            for module in scene["modules"]
        ],
    }


def _step_deg(angle_deg):
    """The extra phase each module needs compared with its left neighbour."""
    return 360 * SPACING_M * math.sin(math.radians(angle_deg)) * FREQUENCY_HZ / SPEED_OF_LIGHT_M_S


def _out_of_step_by(phase, n, angle_deg):
    """How far module n is from the phase it needs for this angle: 0 to 180 degrees."""
    return abs((phase - n * _step_deg(angle_deg) + 180) % 360 - 180)


def _beam_angle(phases):
    """Try every angle and keep the one that fits the phases best.

    simulate() is not told the steering angle, so it has to find it from the codes.
    If several angles fit equally well, the one closest to 0 wins.
    """
    angles = [a for a in ANGLES_DEG if STEER_MIN_DEG <= a <= STEER_MAX_DEG]
    return min(angles, key=lambda a: (sum(_out_of_step_by(p, n, a) for n, p in phases.items()), abs(a)))


def _status(module):
    if module["dead"]:
        return "dead"
    if abs(module["phase_error_deg"]) > DRIFT_PHASE_DEG or abs(module["gain_error_db"]) > DRIFT_GAIN_DB:
        return "drift"
    return "ok"


def _cancel(error_deg):
    """The offset, from -32 to 31, that cancels a phase error."""
    return (round(-(error_deg % 360) / PHASE_STEP_DEG) + 32) % 64 - 32
