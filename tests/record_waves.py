"""Records a short run of the controller, to look at in GTKWave.

Run it from the repo folder with:  python tests/record_waves.py
Then open the recording with:      gtkwave waves/controller.vcd waves/controller.gtkw
"""

import shutil
import tempfile
from pathlib import Path

import cocotb
from cocotb_tools.check_results import get_results
from cocotb_tools.runner import get_runner

from cocotb_controller import NORMAL_TEMP_C, make_message, pulse_load, send, set_temps, start, wait_cycles

REPO = Path(__file__).parent.parent


@cocotb.test()
async def short_demo(dut):
    """Turn on modules 0 and 3, go receive, transmit, receive, then overheat module 3."""
    await start(dut)
    await send(dut, make_message(0, 16, 0, 1), half_ns=40)
    await send(dut, make_message(3, 48, 0, 1), half_ns=40)
    await pulse_load(dut)
    await wait_cycles(dut, 15)
    for tx_mode in (1, 0):
        dut.tx_mode.value = tx_mode
        await wait_cycles(dut, 25)
    set_temps(dut, [NORMAL_TEMP_C] * 3 + [90] + [NORMAL_TEMP_C] * 12)
    await wait_cycles(dut, 15)


def main():
    with tempfile.TemporaryDirectory() as folder:
        runner = get_runner("verilator")
        runner.build(
            sources=sorted((REPO / "rtl").glob("*.v")),
            hdl_toplevel="trm_controller",
            timescale=("1ns", "1ps"),
            build_dir=folder,
            waves=True,
        )
        results = runner.test(
            hdl_toplevel="trm_controller",
            test_module="record_waves",
            build_dir=folder,
            test_dir=folder,
            waves=True,
        )
        if get_results(results) != (1, 0):
            raise SystemExit("The recording failed. See the messages above.")
        recording = REPO / "waves" / "controller.vcd"
        recording.parent.mkdir(exist_ok=True)
        shutil.copyfile(Path(folder) / "dump.vcd", recording)
    print(f"Saved {recording}")


if __name__ == "__main__":
    main()
