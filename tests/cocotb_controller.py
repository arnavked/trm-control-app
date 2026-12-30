"""cocotb tests for the controller. They run inside the simulator."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

CLOCK_NS = 20  # 50 MHz
OFF = (0, 0, 0)
NORMAL_TEMP_C = 45

# A different (phase, attenuator, enable) for every module, so that a mix-up
# between modules or between fields cannot go unnoticed.
ALL_DIFFERENT = [((n * 11 + 5) % 64, (n * 7 + 3) % 32, int(n % 3 != 0)) for n in range(16)]


def make_message(module, phase, atten, enable):
    return module << 12 | phase << 6 | atten << 1 | enable


def read_outputs(dut):
    """Return the (phase, attenuator, enable) of all 16 modules."""
    phases = int(dut.phase_code.value)
    attens = int(dut.atten_code.value)
    enables = int(dut.enable.value)
    return [
        (phases >> (6 * n) & 63, attens >> (5 * n) & 31, enables >> n & 1)
        for n in range(16)
    ]


def set_temps(dut, temps_c):
    """Set the temperature of all 16 modules, given in ID order."""
    dut.temp_c.value = sum(temp << (8 * n) for n, temp in enumerate(temps_c))


async def start(dut):
    """Start the clock and reset the controller."""
    dut.rst.value = 1
    dut.load.value = 0
    dut.tx_mode.value = 0
    set_temps(dut, [NORMAL_TEMP_C] * 16)
    dut.spi_sclk.value = 0
    dut.spi_cs_n.value = 1
    dut.spi_mosi.value = 0
    Clock(dut.clk, CLOCK_NS, unit="ns").start()
    await wait_cycles(dut, 3)
    dut.rst.value = 0
    await wait_cycles(dut, 1)


async def reset(dut):
    """Reset for one clock cycle. The clock must already be running."""
    dut.rst.value = 1
    await wait_cycles(dut, 1)
    dut.rst.value = 0


async def wait_cycles(dut, count):
    # We work on the falling edge, because the controller changes on the rising one.
    for _ in range(count):
        await FallingEdge(dut.clk)


async def send_bits(dut, message, half_ns, bits=16):
    """Send bits in SPI mode 0. The data changes while sclk is low."""
    for bit in range(bits - 1, -1, -1):
        dut.spi_mosi.value = message >> bit & 1
        await Timer(half_ns, unit="ns")
        dut.spi_sclk.value = 1
        await Timer(half_ns, unit="ns")
        dut.spi_sclk.value = 0


async def send(dut, message, half_ns=83, bits=16):
    """Send one whole message. 83 ns is on purpose not in step with the 20 ns clock."""
    dut.spi_cs_n.value = 0
    await send_bits(dut, message, half_ns, bits)
    await Timer(half_ns, unit="ns")
    dut.spi_cs_n.value = 1
    await Timer(half_ns, unit="ns")
    await wait_cycles(dut, 4)  # time to pass through the input registers


async def pulse_load(dut):
    """Hold load high for exactly one clock cycle."""
    dut.load.value = 1
    await wait_cycles(dut, 1)
    dut.load.value = 0


async def record_outputs(dut, history):
    """Save the outputs on every clock cycle."""
    while True:
        await FallingEdge(dut.clk)
        history.append(read_outputs(dut))


@cocotb.test()
async def example_from_context(dut):
    """Module 3, phase 48, attenuator 0, enabled = 0x3C01."""
    assert make_message(3, 48, 0, 1) == 0x3C01
    await start(dut)
    await send(dut, 0x3C01)
    await pulse_load(dut)

    expected = [OFF] * 16
    expected[3] = (48, 0, 1)
    assert read_outputs(dut) == expected


@cocotb.test()
async def all_modules_change_together_and_only_on_load(dut):
    await start(dut)
    history = []
    cocotb.start_soon(record_outputs(dut, history))

    for n in range(16):
        await send(dut, make_message(n, *ALL_DIFFERENT[n]))
    await wait_cycles(dut, 20)
    assert len(history) > 1000
    assert all(outputs == [OFF] * 16 for outputs in history), "an output changed before load"

    history.clear()
    await pulse_load(dut)
    await wait_cycles(dut, 20)
    # Every cycle shows all old values or all new values, never a mixture.
    assert all(outputs in ([OFF] * 16, ALL_DIFFERENT) for outputs in history)
    assert read_outputs(dut) == ALL_DIFFERENT


@cocotb.test()
async def one_new_message_leaves_the_other_modules_alone(dut):
    await start(dut)
    for n in range(16):
        await send(dut, make_message(n, *ALL_DIFFERENT[n]))
    await pulse_load(dut)

    await send(dut, make_message(7, 1, 2, 0))
    await send(dut, make_message(7, 63, 31, 1))  # the newest message wins
    assert read_outputs(dut) == ALL_DIFFERENT

    await pulse_load(dut)
    expected = list(ALL_DIFFERENT)
    expected[7] = (63, 31, 1)
    assert read_outputs(dut) == expected


@cocotb.test()
async def reset_clears_active_and_waiting_values(dut):
    await start(dut)
    await send(dut, make_message(0, 63, 31, 1))
    await pulse_load(dut)
    await send(dut, make_message(15, 63, 31, 1))  # still waiting when reset comes

    dut.rst.value = 1
    await wait_cycles(dut, 1)
    assert read_outputs(dut) == [OFF] * 16

    dut.rst.value = 0
    await pulse_load(dut)
    assert read_outputs(dut) == [OFF] * 16


@cocotb.test()
async def bits_are_ignored_when_not_selected(dut):
    await start(dut)
    await send(dut, 0x3C01)
    await send_bits(dut, 0xFFFF, half_ns=83)  # cs_n stays high
    await wait_cycles(dut, 4)
    await send(dut, make_message(5, 1, 2, 1))  # the stray bits must not count here
    await pulse_load(dut)

    expected = [OFF] * 16
    expected[3] = (48, 0, 1)
    expected[5] = (1, 2, 1)
    assert read_outputs(dut) == expected
    assert dut.spi_error.value == 0


@cocotb.test()
async def fastest_allowed_spi_clock_works(dut):
    await start(dut)
    for n in range(16):
        await Timer(n + 1, unit="ns")  # start each message at a different point in the clock cycle
        await send(dut, make_message(n, *ALL_DIFFERENT[n]), half_ns=2 * CLOCK_NS)
    await wait_cycles(dut, 1)
    await pulse_load(dut)
    assert read_outputs(dut) == ALL_DIFFERENT
