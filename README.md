# trm-control-app

The controller and web dashboard for a virtual X-band phased-array radar. A Verilog controller safely sets 16 transmit/receive (TR) modules, and a web app lets you steer the beam, break modules and calibrate them.

This is one half of a two-person project. The other half, `trm-engine`, contains the radar and circuit models. Both will be merged into `trm-platform`. Until then, this app uses a simple fake engine.

> **Simulation only.** No hardware was built or measured.

## Status

| Phase | Work | Done |
|---|---|---|
| B0 | Setup | ☑ |
| B1 | Basic Verilog controller | ☑ |
| B2 | Safe transmit/receive switching | ☑ |
| B3 | Protection | ☑ |
| B4 | Full testing | ☑ |
| B5 | Python bridge | ☑ |
| B6 | Backend | ☑ |
| B7 | Dashboard and release | ☐ |

## Main numbers

16 modules · 16-bit SPI messages · 50 MHz clock · 200 ns safety gap · shutdown at 85 °C

## Install and test

Needs Python 3.12, Verilator 5.036 or newer, Yosys, GTKWave and, from phase B7, Node.js. On Windows, use WSL2 with Ubuntu 24.04 and run everything below inside Ubuntu.

**1. Install the tools.**

```
sudo apt update
sudo apt install -y git help2man perl python3-venv python3-dev make autoconf g++ flex bison ccache libfl2 libfl-dev zlib1g-dev yosys gtkwave
```

**2. Build Verilator.** Ubuntu 24.04 only offers version 5.020, which is too old for cocotb 2.1.

```
git clone --depth 1 --branch v5.054 https://github.com/verilator/verilator ~/tools/verilator
cd ~/tools/verilator
autoconf
./configure --prefix="$HOME/.local"
make -j4
make install
```

Close Ubuntu and open it again, then check that `verilator --version` says 5.054.

**3. Install this project and run its tests**, from inside this repo's folder.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make -C sim
pytest
```

`make -C sim` turns the Verilog into the program that `apply()` runs. Run it again whenever you change a file in `rtl/`.

## See the signals

This records a short run of the controller and opens it in GTKWave:

```
python tests/record_waves.py
gtkwave waves/controller.vcd waves/controller.gtkw
```

![GTKWave showing the controller changing from receive to transmit and back](waves/controller.png)

The numbers are hexadecimal, with one bit per module: `0009` means modules 0 and 3 are on. When `tx_mode` changes, `lna_on` and `pa_on` are both `0000` for 200 ns before the other side turns on. Near the end, module 3 gets too hot and switches off, so `0009` becomes `0001`. This is a simulation, not a measurement.

## Run the app

The backend works now. Run these from inside this repo's folder, in Ubuntu:

```
source .venv/bin/activate
make -C sim
uvicorn backend.main:app --reload
```

Then open http://localhost:8000/docs in a browser to see and try every route. For now the beam comes from a simple fake engine, so it is a made-up shape and not a radar result. The controller part is the real Verilog.

The dashboard comes with phase B7. It will run in a second terminal:

```
cd dashboard
npm install
npm run dev
```

## Tools

Verilog, Verilator, cocotb, GTKWave, Yosys, Python, FastAPI, React, Plotly

## Files to read

- `CONTEXT.md`: the full idea, plan and phases
- `CONTRACT.md`: the data formats shared with `trm-engine`
- `CLAUDE.md`: instructions for Claude Code

## Licence

MIT
