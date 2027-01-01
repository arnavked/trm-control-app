"""The only file that calls the engine.

At the merge, only the import below changes:
    import trm_engine as engine
"""

from backend import fake_engine as engine
from trm_controller.contract import check_corrections, check_result, check_settings

# The dashboard shows this, so nobody mistakes the made-up beam for a real result.
USING_FAKE_ENGINE = engine.__name__ == "backend.fake_engine"


def steer(angle_deg, mode):
    return _checked(check_settings, "steer", engine.steer(angle_deg, mode))


def simulate(settings, scene):
    return _checked(check_result, "simulate", engine.simulate(settings, scene))


def calibrate(scene):
    return _checked(check_corrections, "calibrate", engine.calibrate(scene))


def _checked(check, name, data):
    """Return the engine's answer if it follows the contract.

    A wrong answer is the engine's fault, not the user's, so it must not be a
    ValueError. That would tell the user that their input was wrong.
    """
    try:
        check(data)
    except ValueError as error:
        raise RuntimeError(f"The engine's {name}() broke the contract: {error}") from error
    return data
