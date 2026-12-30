"""Checks that the Verilog tools work: Verilator builds a design and cocotb tests it."""

from pathlib import Path

from cocotb_tools.check_results import get_results
from cocotb_tools.runner import get_runner

HERE = Path(__file__).parent


def test_verilator_and_cocotb_work(tmp_path):
    runner = get_runner("verilator")
    runner.build(
        sources=[HERE / "smoke_counter.v"],
        hdl_toplevel="smoke_counter",
        build_args=["-Wall"],
        timescale=("1ns", "1ps"),
        build_dir=tmp_path,
    )
    results = runner.test(
        hdl_toplevel="smoke_counter",
        test_module="cocotb_smoke",
        build_dir=tmp_path,
        test_dir=tmp_path,
    )
    tests_run, failures = get_results(results)
    assert (tests_run, failures) == (1, 0)
