"""The cocotb half of the smoke test. It runs inside the simulator."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge


@cocotb.test()
async def counter_counts_and_resets(dut):
    dut.rst.value = 1
    Clock(dut.clk, 20, unit="ns").start()  # 20 ns per cycle = 50 MHz

    # The counter changes on the rising edge, so we look at it on the falling
    # edge, when its value is steady.
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    assert dut.count.value == 0

    dut.rst.value = 0
    for expected in range(1, 20):
        await FallingEdge(dut.clk)
        assert dut.count.value == expected % 16  # 4 bits, so 15 is followed by 0

    dut.rst.value = 1
    await FallingEdge(dut.clk)
    assert dut.count.value == 0
