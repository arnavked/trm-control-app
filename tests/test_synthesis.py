"""Uses Yosys to check that the Verilog can become real logic gates."""

import subprocess
from pathlib import Path

RTL = Path(__file__).parent.parent / "rtl"


def test_design_becomes_gates_without_latches():
    files = " ".join(sorted(path.name for path in RTL.glob("*.v")))
    script = "; ".join(
        [
            f"read_verilog {files}",
            "synth -flatten -top trm_controller",  # turn the design into gates
            "check -assert",  # no loops, no wires driven twice
            "select -assert-none t:*LATCH*",  # no accidental latches
        ]
    )
    result = subprocess.run(["yosys", "-p", script], cwd=RTL, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout[-2000:] + result.stderr
