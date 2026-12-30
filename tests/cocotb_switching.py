"""cocotb tests for safe switching between transmit (PA) and receive (LNA).

The most important rule of the project: the PA and LNA are never on together,
and everything is off for at least 10 clock cycles between them.
"""

import random

import cocotb
from cocotb.triggers import FallingEdge

from cocotb_controller import (
    ALL_DIFFERENT,
    NORMAL_TEMP_C,
    make_message,
    pulse_load,
    send,
    set_temps,
    start,
    wait_cycles,
)

OFF_CYCLES = 10
ENABLED = sum(enable << n for n, (_, _, enable) in enumerate(ALL_DIFFERENT))


async def check_every_cycle(dut, pa, lna, gaps):
    """Fail the test if the rule is broken in any clock cycle.

    pa and lna are signals of any width: one PA being on counts as "PA on".
    The length of every gap between PA and LNA is saved in the list gaps.
    """
    last_on = None
    off_cycles = 0
    while True:
        await FallingEdge(dut.clk)
        pa_on, lna_on = int(pa.value) != 0, int(lna.value) != 0
        assert not (pa_on and lna_on), "PA and LNA are on together"
        if not pa_on and not lna_on:
            off_cycles += 1
            continue
        now_on = "pa" if pa_on else "lna"
        if last_on not in (None, now_on):
            assert off_cycles >= OFF_CYCLES, f"only {off_cycles} off cycles from {last_on} to {now_on}"
            gaps.append(off_cycles)
        last_on = now_on
        off_cycles = 0


async def start_checked(dut):
    """Reset, then watch every cycle. Returns the list of gap lengths.

    A reset also clears every enable bit, which hides the switching on the
    pa_on and lna_on pins. So we watch the sequencer's own outputs as well.
    """
    await start(dut)
    pin_gaps, gaps = [], []
    sequencer = dut.sequencer
    cocotb.start_soon(check_every_cycle(dut, dut.pa_on, dut.lna_on, pin_gaps))
    cocotb.start_soon(check_every_cycle(dut, sequencer.pa_allowed, sequencer.lna_allowed, gaps))
    return gaps


async def enable_modules(dut):
    for n in range(16):
        await send(dut, make_message(n, *ALL_DIFFERENT[n]))
    await pulse_load(dut)


def amps(dut):
    return int(dut.pa_on.value), int(dut.lna_on.value)


@cocotb.test()
async def switches_through_the_full_sequence(dut):
    """Receive, off, transmit, off, receive. Only enabled modules turn on."""
    gaps = await start_checked(dut)
    await enable_modules(dut)
    assert amps(dut) == (0, ENABLED)

    for tx_mode, expected in [(1, (ENABLED, 0)), (0, (0, ENABLED)), (1, (ENABLED, 0))]:
        dut.tx_mode.value = tx_mode
        for _ in range(OFF_CYCLES):
            await wait_cycles(dut, 1)
            assert amps(dut) == (0, 0)
        for _ in range(30):
            await wait_cycles(dut, 1)
            assert amps(dut) == expected
    assert gaps == [OFF_CYCLES] * 3


@cocotb.test()
async def changing_back_during_the_gap_is_safe(dut):
    """Ask for the other mode, then change back after 1, 2, 3 ... cycles."""
    await start_checked(dut)
    await enable_modules(dut)
    for first in (1, 0):
        for delay in range(1, 2 * OFF_CYCLES + 5):
            dut.tx_mode.value = first
            await wait_cycles(dut, delay)
            dut.tx_mode.value = 1 - first
            await wait_cycles(dut, 3 * OFF_CYCLES)
            assert amps(dut) == ((0, ENABLED) if first else (ENABLED, 0))


@cocotb.test()
async def reset_in_the_middle_is_safe(dut):
    """Reset at every point of a mode change, in both directions."""
    gaps = await start_checked(dut)
    sequencer = dut.sequencer
    for new_mode in (0, 1):
        for delay in range(2 * OFF_CYCLES):
            dut.tx_mode.value = 1 - new_mode
            await wait_cycles(dut, 3 * OFF_CYCLES)
            old_side = sequencer.lna_allowed if new_mode else sequencer.pa_allowed
            assert old_side.value == 1

            dut.tx_mode.value = new_mode
            await wait_cycles(dut, delay)
            dut.rst.value = 1
            await wait_cycles(dut, 1)
            dut.rst.value = 0
            # Everything is off from the reset on, for the full off time.
            for _ in range(OFF_CYCLES):
                assert sequencer.pa_allowed.value == 0
                assert sequencer.lna_allowed.value == 0
                assert amps(dut) == (0, 0)
                await wait_cycles(dut, 1)
            new_side = sequencer.pa_allowed if new_mode else sequencer.lna_allowed
            assert new_side.value == 1
    assert len(gaps) >= 2 * 2 * OFF_CYCLES


@cocotb.test()
async def reset_turns_running_amplifiers_off(dut):
    await start_checked(dut)
    await enable_modules(dut)
    dut.tx_mode.value = 1
    await wait_cycles(dut, 2 * OFF_CYCLES)
    assert amps(dut) == (ENABLED, 0)

    dut.rst.value = 1
    await wait_cycles(dut, 1)
    assert amps(dut) == (0, 0)
    dut.rst.value = 0
    await wait_cycles(dut, 3 * OFF_CYCLES)
    assert amps(dut) == (0, 0)  # reset also cleared every enable bit


@cocotb.test()
async def random_mode_changes_and_resets_are_safe(dut):
    """20000 cycles of random mode changes, new settings, hot modules and resets."""
    gaps = await start_checked(dut)
    rng = random.Random(1)  # a fixed seed, so every run is the same

    async def keep_sending_settings():
        while True:
            await send(dut, make_message(rng.randrange(16), 0, 0, rng.choice([0, 1, 1])))
            await pulse_load(dut)

    cocotb.start_soon(keep_sending_settings())
    for _ in range(20000):
        await wait_cycles(dut, 1)
        if rng.random() < 0.05:
            dut.tx_mode.value = rng.randrange(2)
        dut.rst.value = int(rng.random() < 0.002)
        temps_c = [NORMAL_TEMP_C] * 16
        if rng.random() < 0.005:
            temps_c[rng.randrange(16)] = 90
        set_temps(dut, temps_c)
    assert len(gaps) > 100, "the test did not switch often enough to prove anything"
