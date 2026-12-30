"""Runs the real Verilog controller from Python.

The Verilog is turned into a normal program by "make -C sim". apply() starts
that program, gives it the settings as numbers, and reads back what the
Verilog did.
"""

import math
import subprocess
from pathlib import Path

from trm_controller.contract import NUM_MODULES, VERSION, check_settings, check_temps

PROGRAM = Path(__file__).parent.parent / "sim" / "obj_dir" / "trm_sim"
TIMEOUT_S = 10  # it normally needs a few milliseconds


def apply(settings, temps_c):
    """Send the settings through the Verilog controller and return what it really used.

    Codes come back unchanged. A module at 85 °C or hotter comes back with
    enabled = False.

    Raises ValueError if the input is wrong, and RuntimeError if the Verilog
    program is missing or fails.
    """
    check_settings(settings)
    check_temps(temps_c)

    tx = settings["mode"] == "tx"
    numbers = [int(tx)]
    for module, temp in zip(settings["modules"], temps_c):
        # The controller takes whole degrees. Rounding down keeps 84.9 below 85.
        numbers += [
            module["phase_code"],
            module["atten_code"],
            int(module["enabled"]),
            math.floor(temp),
        ]

    pa_on, lna_on, spi_error, *values = _run_verilog(numbers)
    modules = [
        {
            "id": n,
            "phase_code": values[3 * n],
            "atten_code": values[3 * n + 1],
            "enabled": values[3 * n + 2] == 1,
        }
        for n in range(NUM_MODULES)
    ]

    # The amplifiers that are on must fit the mode and the enabled modules.
    on = sum(module["enabled"] << module["id"] for module in modules)
    if spi_error or (pa_on, lna_on) != ((on, 0) if tx else (0, on)):
        raise RuntimeError(
            f"The Verilog controller ended in a wrong state: "
            f"pa_on={pa_on:#06x}, lna_on={lna_on:#06x}, spi_error={spi_error}"
        )
    return {"version": VERSION, "mode": settings["mode"], "modules": modules}


def _run_verilog(numbers):
    """Run the program once. Return the numbers it prints."""
    if not PROGRAM.is_file():
        raise RuntimeError(
            f"The Verilog program is not built: {PROGRAM} does not exist. "
            f"Run 'make -C sim' in the repo folder first."
        )
    try:
        result = subprocess.run(
            [str(PROGRAM), *map(str, numbers)], capture_output=True, text=True, timeout=TIMEOUT_S
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"The Verilog program did not finish within {TIMEOUT_S} seconds.") from None
    except OSError as error:
        raise RuntimeError(
            f"The Verilog program could not be started: {error}. On Windows, run this inside Ubuntu (WSL2)."
        ) from error

    if result.returncode != 0:
        raise RuntimeError(
            f"The Verilog program failed with code {result.returncode}: {result.stderr.strip()}"
        )
    output = result.stdout.split()
    expected = 3 + 3 * NUM_MODULES
    if len(output) != expected or not all(number.isdecimal() for number in output):
        raise RuntimeError(
            f"The Verilog program should print {expected} numbers, but it printed: {result.stdout[:200]!r}"
        )
    return [int(number) for number in output]
