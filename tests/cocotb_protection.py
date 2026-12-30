"""cocotb tests for the protection: hot modules, bad messages and reset."""

import cocotb

from cocotb_controller import (
    ALL_DIFFERENT,
    NORMAL_TEMP_C,
    OFF,
    make_message,
    pulse_load,
    read_outputs,
    reset,
    send,
    set_temps,
    start,
    wait_cycles,
)

# The codes are all different again, but here every module is enabled.
ALL_ON = [(phase, atten, 1) for phase, atten, _ in ALL_DIFFERENT]


async def turn_all_modules_on(dut):
    for n in range(16):
        await send(dut, make_message(n, *ALL_ON[n]))
    await pulse_load(dut)
    assert read_outputs(dut) == ALL_ON


def switched_off(settings, modules):
    """The same settings, but with these modules off. Their codes do not change."""
    return [(p, a, 0 if n in modules else e) for n, (p, a, e) in enumerate(settings)]


def running(dut):
    """Which modules have an amplifier on, as 16 bits."""
    return int(dut.pa_on.value) | int(dut.lna_on.value)


@cocotb.test()
async def module_switches_off_at_85_but_not_at_84(dut):
    await start(dut)
    await turn_all_modules_on(dut)
    temps_c = [NORMAL_TEMP_C] * 16

    temps_c[3] = 84
    set_temps(dut, temps_c)
    await wait_cycles(dut, 50)
    assert read_outputs(dut) == ALL_ON
    assert running(dut) == 0xFFFF

    temps_c[3] = 85
    set_temps(dut, temps_c)
    await wait_cycles(dut, 1)  # off after a single clock cycle
    assert read_outputs(dut) == switched_off(ALL_ON, {3})
    assert running(dut) == 0xFFFF & ~(1 << 3)


@cocotb.test()
async def each_module_has_its_own_heat_protection(dut):
    """Heat the modules one after another. The others keep working in both modes."""
    await start(dut)
    await turn_all_modules_on(dut)
    hot = set()
    for n in (3, 0, 15, 8, 1, 14, 7, 10, 2, 13, 4, 11, 5, 12, 6, 9):
        temps_c = [NORMAL_TEMP_C] * 16
        temps_c[n] = 85 + n * 11  # up to 250, so the highest bit is tested too
        set_temps(dut, temps_c)
        await wait_cycles(dut, 1)
        hot.add(n)
        still_on = 0xFFFF & ~sum(1 << h for h in hot)
        for tx_mode in (1, 0):
            dut.tx_mode.value = tx_mode
            await wait_cycles(dut, 20)
            assert read_outputs(dut) == switched_off(ALL_ON, hot)
            assert int(dut.pa_on.value) == (still_on if tx_mode else 0)
            assert int(dut.lna_on.value) == (0 if tx_mode else still_on)


@cocotb.test()
async def hot_module_stays_off_until_reset(dut):
    await start(dut)
    await turn_all_modules_on(dut)

    temps_c = [NORMAL_TEMP_C] * 16
    temps_c[3] = 90
    set_temps(dut, temps_c)
    await wait_cycles(dut, 1)
    set_temps(dut, [NORMAL_TEMP_C] * 16)  # hot for one cycle only, then cool again
    await wait_cycles(dut, 50)
    assert read_outputs(dut) == switched_off(ALL_ON, {3})

    await send(dut, make_message(3, *ALL_ON[3]))  # tell it to turn on again
    await pulse_load(dut)
    await wait_cycles(dut, 50)
    assert read_outputs(dut) == switched_off(ALL_ON, {3})
    assert running(dut) == 0xFFFF & ~(1 << 3)

    await reset(dut)
    await turn_all_modules_on(dut)  # after a reset it works again


@cocotb.test()
async def module_that_is_still_hot_after_reset_stays_off(dut):
    await start(dut)
    temps_c = [NORMAL_TEMP_C] * 16
    temps_c[3] = 90
    set_temps(dut, temps_c)
    await reset(dut)

    for n in range(16):
        await send(dut, make_message(n, *ALL_ON[n]))
    await pulse_load(dut)
    assert read_outputs(dut) == switched_off(ALL_ON, {3})


@cocotb.test()
async def message_with_wrong_length_changes_nothing(dut):
    # 32 and 48 are multiples of 16, and 48 = 32 + 16 would fool a 5-bit
    # counter that starts again at 0.
    await start(dut)
    for bits in (0, 1, 8, 15, 17, 24, 32, 48):
        await reset(dut)
        await send(dut, 0x3C01)
        assert dut.spi_error.value == 0

        await send(dut, (1 << bits) - 1, bits=bits)
        assert dut.spi_error.value == 1, f"no error for {bits} bits"
        await pulse_load(dut)
        expected = [OFF] * 16
        expected[3] = (48, 0, 1)
        assert read_outputs(dut) == expected, f"a message of {bits} bits changed something"

        # The next good message works, and the error stays visible until reset.
        await send(dut, make_message(5, 1, 2, 1))
        await pulse_load(dut)
        expected[5] = (1, 2, 1)
        assert read_outputs(dut) == expected
        assert dut.spi_error.value == 1


@cocotb.test()
async def reset_turns_everything_off(dut):
    await start(dut)
    for tx_mode in (0, 1):
        dut.tx_mode.value = tx_mode
        await turn_all_modules_on(dut)
        await send(dut, 0b101, bits=3)
        await wait_cycles(dut, 20)
        assert running(dut) == 0xFFFF
        assert dut.spi_error.value == 1

        await reset(dut)
        for _ in range(50):
            assert read_outputs(dut) == [OFF] * 16
            assert running(dut) == 0
            assert dut.spi_error.value == 0
            await wait_cycles(dut, 1)
