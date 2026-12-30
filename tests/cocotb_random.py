"""Sends random commands and compares the Verilog with a simple Python model.

The model says what the controller should do, without any of the details of how
the Verilog does it. If the two ever disagree, one of them has a bug.
"""

import random
from collections import Counter

import cocotb
from cocotb.triggers import Timer

from cocotb_controller import (
    CLOCK_NS,
    NORMAL_TEMP_C,
    OFF,
    pulse_load,
    read_outputs,
    reset,
    send,
    set_temps,
    wait_cycles,
)
from cocotb_switching import start_checked

NUM_COMMANDS = 2000
SETTLE_CYCLES = 12  # a mode change needs 10 off cycles, plus one on each side


class Model:
    """What the controller should do, in plain Python."""

    def __init__(self):
        self.tx_mode = 0
        self.temps_c = [NORMAL_TEMP_C] * 16
        self.reset()

    def reset(self):
        self.waiting = [OFF] * 16
        self.active = [OFF] * 16
        self.hot = set()
        self.spi_error = 0
        self.measure_temps()  # a module that is still hot trips again at once

    def receive(self, message, bits):
        if bits == 16:
            module = message >> 12
            self.waiting[module] = (message >> 6 & 63, message >> 1 & 31, message & 1)
        else:
            self.spi_error = 1

    def load(self):
        self.active = list(self.waiting)

    def measure_temps(self):
        self.hot |= {n for n, temp in enumerate(self.temps_c) if temp >= 85}

    def outputs(self):
        """Return the settings, pa_on, lna_on and spi_error."""
        settings = [
            (phase, atten, 0 if n in self.hot else enable)
            for n, (phase, atten, enable) in enumerate(self.active)
        ]
        on = sum(enable << n for n, (_, _, enable) in enumerate(settings))
        return settings, on if self.tx_mode else 0, 0 if self.tx_mode else on, self.spi_error


def controller_outputs(dut):
    """The same four things, read from the Verilog."""
    return read_outputs(dut), int(dut.pa_on.value), int(dut.lna_on.value), int(dut.spi_error.value)


@cocotb.test()
async def random_commands_match_the_model(dut):
    await start_checked(dut)  # also checks the PA and LNA rule on every cycle
    model = Model()
    rng = random.Random(1)  # a fixed seed, so every run is the same
    used = Counter()

    for step in range(NUM_COMMANDS):
        command = rng.choices(
            ["message", "bad message", "load", "mode", "temps", "reset"],
            weights=[50, 5, 20, 12, 10, 3],
        )[0]
        await Timer(rng.randrange(1, CLOCK_NS // 2), unit="ns")  # SPI is not in step with clk

        if command in ("message", "bad message"):
            bits = 16 if command == "message" else rng.choice([n for n in range(40) if n != 16])
            message = rng.getrandbits(bits)
            await send(dut, message, half_ns=2 * CLOCK_NS, bits=bits)
            model.receive(message, bits)
        elif command == "load":
            await wait_cycles(dut, 1)
            await pulse_load(dut)
            model.load()
        elif command == "mode":
            model.tx_mode = rng.randrange(2)
            await wait_cycles(dut, 1)
            dut.tx_mode.value = model.tx_mode
        elif command == "temps":
            model.temps_c = [rng.randrange(85) for _ in range(16)]
            model.temps_c[rng.randrange(16)] = rng.choice([84, 85, 86, rng.randrange(256)])
            await wait_cycles(dut, 1)
            set_temps(dut, model.temps_c)
            model.measure_temps()
        else:
            await wait_cycles(dut, 1)
            await reset(dut)
            model.reset()

        await wait_cycles(dut, SETTLE_CYCLES)
        assert controller_outputs(dut) == model.outputs(), f"different after step {step}: {command}"
        used[command] += 1
        _, pa_on, lna_on, _ = model.outputs()
        used["PA on"] += pa_on != 0
        used["LNA on"] += lna_on != 0
        used["hot"] += bool(model.hot)

    dut._log.info("Commands and states seen: %s", dict(used))
    # Make sure that the random choices really tried everything.
    assert len(used) == 9 and min(used.values()) >= 30, used
