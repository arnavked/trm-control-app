"""Constants and input checks from CONTRACT.md (version 1).

Every check_...() function returns None when the data is good and raises
ValueError when it is not. The message says which field is wrong. The data is
only read, never changed.
"""

import math

# --- Fixed values (contract section 1) ---

VERSION = 1

FREQUENCY_HZ = 10e9
SPEED_OF_LIGHT_M_S = 299_792_458
NUM_MODULES = 16
SPACING_M = 0.015

PHASE_CODE_MAX = 63
PHASE_STEP_DEG = 5.625
ATTEN_CODE_MAX = 31
ATTEN_STEP_DB = 0.5

STEER_MIN_DEG = -60
STEER_MAX_DEG = 60

MODES = ("tx", "rx")

# --- Limits of the data formats (contract sections 2 and 3) ---

MAX_TARGETS = 5
RANGE_MIN_M = 1000
RANGE_MAX_M = 14000
TEMP_MIN_C = 0
TEMP_MAX_C = 150
SHUTDOWN_TEMP_C = 85

NUM_ANGLES = 361
ANGLE_START_DEG = -90
ANGLE_STEP_DEG = 0.5
PATTERN_MIN_DB = -60
STATUSES = ("ok", "drift", "dead")

PHASE_OFFSET_MIN = -32
PHASE_OFFSET_MAX = 31
ATTEN_OFFSET_MAX = 31


# --- Public checks ---


def check_steer_inputs(angle_deg, mode):
    """Check the two inputs of steer()."""
    _check_number(angle_deg, "angle_deg", STEER_MIN_DEG, STEER_MAX_DEG)
    _check_choice(mode, "mode", MODES)


def check_settings(settings):
    """Check a settings dictionary: what each module is told to do."""
    _check_version(settings, "settings")
    _check_choice(_get(settings, "mode", "settings"), "settings.mode", MODES)
    for module, where in _modules(settings, "settings"):
        _check_int(_get(module, "phase_code", where), f"{where}.phase_code", 0, PHASE_CODE_MAX)
        _check_int(_get(module, "atten_code", where), f"{where}.atten_code", 0, ATTEN_CODE_MAX)
        _check_bool(_get(module, "enabled", where), f"{where}.enabled")


def check_temps(temps_c):
    """Check the temps_c input of apply(): 16 temperatures in ID order."""
    _check_list(temps_c, "temps_c", NUM_MODULES)
    for i, temp in enumerate(temps_c):
        _check_number(temp, f"temps_c[{i}]", TEMP_MIN_C, TEMP_MAX_C)


def check_scene(scene):
    """Check a scene dictionary: the test situation."""
    _check_version(scene, "scene")
    _check_int(_get(scene, "seed", "scene"), "scene.seed")

    targets = _get(scene, "targets", "scene")
    _check_list(targets, "scene.targets")
    if len(targets) > MAX_TARGETS:
        raise ValueError(f"scene.targets must have at most {MAX_TARGETS} entries, got {len(targets)}")
    for i, target in enumerate(targets):
        where = f"scene.targets[{i}]"
        _check_number(_get(target, "range_m", where), f"{where}.range_m", RANGE_MIN_M, RANGE_MAX_M)
        _check_number(_get(target, "angle_deg", where), f"{where}.angle_deg", STEER_MIN_DEG, STEER_MAX_DEG)
        _check_number(_get(target, "snr_db", where), f"{where}.snr_db")

    for module, where in _modules(scene, "scene"):
        _check_number(_get(module, "temp_c", where), f"{where}.temp_c", TEMP_MIN_C, TEMP_MAX_C)
        _check_number(_get(module, "phase_error_deg", where), f"{where}.phase_error_deg")
        _check_number(_get(module, "gain_error_db", where), f"{where}.gain_error_db")
        _check_bool(_get(module, "dead", where), f"{where}.dead")


def check_result(result):
    """Check a result dictionary: what the radar saw."""
    _check_version(result, "result")

    angles = _get(result, "angles_deg", "result")
    _check_list(angles, "result.angles_deg", NUM_ANGLES)
    for i, angle in enumerate(angles):
        where = f"result.angles_deg[{i}]"
        expected = ANGLE_START_DEG + i * ANGLE_STEP_DEG
        _check_number(angle, where)
        if abs(angle - expected) > 1e-6:  # allows tiny floating-point rounding
            raise ValueError(f"{where} must be {expected}, got {angle}")

    pattern = _get(result, "pattern_db", "result")
    _check_list(pattern, "result.pattern_db", NUM_ANGLES)
    for i, value in enumerate(pattern):
        # The contract gives a lowest value but no highest one.
        _check_number(value, f"result.pattern_db[{i}]", PATTERN_MIN_DB)

    targets = _get(result, "targets", "result")
    _check_list(targets, "result.targets")
    for i, target in enumerate(targets):
        # The contract sets limits for scene targets, but not for detected ones.
        where = f"result.targets[{i}]"
        _check_number(_get(target, "range_m", where), f"{where}.range_m")
        _check_number(_get(target, "angle_deg", where), f"{where}.angle_deg")

    for module, where in _modules(result, "result"):
        _check_number(_get(module, "temp_c", where), f"{where}.temp_c", TEMP_MIN_C, TEMP_MAX_C)
        _check_choice(_get(module, "status", where), f"{where}.status", STATUSES)


def check_corrections(corrections):
    """Check a corrections dictionary: how to repair the settings."""
    _check_version(corrections, "corrections")
    for module, where in _modules(corrections, "corrections"):
        _check_int(
            _get(module, "phase_offset", where), f"{where}.phase_offset", PHASE_OFFSET_MIN, PHASE_OFFSET_MAX
        )
        _check_int(_get(module, "atten_offset", where), f"{where}.atten_offset", 0, ATTEN_OFFSET_MAX)


# --- Small helpers. "where" is the name shown in the error message. ---


def _get(data, field, where):
    """Return data[field], or raise a clear error if it is not there."""
    if not isinstance(data, dict):
        raise ValueError(f"{where} must be a dictionary, got {type(data).__name__}")
    if field not in data:
        raise ValueError(f"{where} is missing the field '{field}'")
    return data[field]


def _check_version(data, where):
    version = _get(data, "version", where)
    _check_int(version, f"{where}.version")
    if version != VERSION:
        raise ValueError(f"{where}.version must be {VERSION}, got {version}")


def _modules(data, where):
    """Check there are 16 modules in ID order. Return (module, name) pairs."""
    modules = _get(data, "modules", where)
    _check_list(modules, f"{where}.modules", NUM_MODULES)
    pairs = []
    for i, module in enumerate(modules):
        name = f"{where}.modules[{i}]"
        module_id = _get(module, "id", name)
        _check_int(module_id, f"{name}.id")
        if module_id != i:
            raise ValueError(f"{name}.id must be {i} (modules go in ID order), got {module_id}")
        pairs.append((module, name))
    return pairs


def _check_list(value, where, length=None):
    if not isinstance(value, list):
        raise ValueError(f"{where} must be a list, got {type(value).__name__}")
    if length is not None and len(value) != length:
        raise ValueError(f"{where} must have {length} entries, got {len(value)}")


def _check_bool(value, where):
    if not isinstance(value, bool):
        raise ValueError(f"{where} must be true or false, got {value!r}")


def _check_choice(value, where, choices):
    if value not in choices:
        raise ValueError(f"{where} must be one of {', '.join(choices)}, got {value!r}")


def _check_int(value, where, low=None, high=None):
    # Python counts True as 1, so bool has to be refused by name.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{where} must be a whole number, got {value!r}")
    _check_limits(value, where, low, high)


def _check_number(value, where, low=None, high=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{where} must be a number, got {value!r}")
    # NaN would slip through the limits below, because NaN < low is False.
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{where} must be a normal number, got {value!r}")
    _check_limits(value, where, low, high)


def _check_limits(value, where, low, high):
    if low is not None and value < low:
        raise ValueError(f"{where} must be at least {low}, got {value}")
    if high is not None and value > high:
        raise ValueError(f"{where} must be at most {high}, got {value}")
