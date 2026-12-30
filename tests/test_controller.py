"""Builds the Verilog controller with Verilator and runs its cocotb tests."""

from pathlib import Path

from cocotb_tools.check_results import get_results
from cocotb_tools.runner import get_runner

RTL = Path(__file__).parent.parent / "rtl"


def test_controller(tmp_path):
    runner = get_runner("verilator")
    runner.build(
        sources=sorted(RTL.glob("*.v")),
        hdl_toplevel="trm_controller",
        build_args=["-Wall"],
        timescale=("1ns", "1ps"),
        build_dir=tmp_path,
    )
    results = runner.test(
        hdl_toplevel="trm_controller",
        test_module=["cocotb_controller", "cocotb_switching", "cocotb_protection", "cocotb_random"],
        build_dir=tmp_path,
        test_dir=tmp_path,
    )
    tests_run, failures = get_results(results)
    assert tests_run > 0
    assert failures == 0
