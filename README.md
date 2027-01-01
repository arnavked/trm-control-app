# trm-control-app

The controller and web dashboard for a virtual X-band phased-array radar. A Verilog controller safely sets 16 transmit/receive (TR) modules, and a web app lets you steer the beam, break modules and calibrate them.

This is one half of a two-person project. The other half, `trm-engine`, contains the radar and circuit models. Both will be merged into `trm-platform`. Until then, this app uses a simple fake engine.

> **Simulation only.** No hardware was built or measured.

![The dashboard after the demo: modules 4 and 11 are dead, five modules drifted and were corrected, and the controller switched off module 8 because it is hot](dashboard/screenshot.png)

The beam in this picture comes from the fake engine, so its shape is made up. The controller behind it is the real Verilog.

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

Needs Python 3.12, Verilator 5.036 or newer, Yosys, GTKWave and Node.js 22.12 or newer. On Windows, use WSL2 with Ubuntu 24.04 and run everything below inside Ubuntu.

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

**3. Install Node.js** for the dashboard. Ubuntu 24.04 only offers version 18, which is too old.

```
curl -fLO https://nodejs.org/dist/v26.15.1/node-v26.15.1-linux-x64.tar.xz
tar -xf node-v26.15.1-linux-x64.tar.xz -C ~/.local --strip-components=1
rm node-v26.15.1-linux-x64.tar.xz
```

Close Ubuntu and open it again, then check that `verilator --version` says 5.054 and `node --version` says v26.15.1.

**4. Install this project and run its tests.**

```
git clone https://github.com/arnavked/trm-control-app
cd trm-control-app
```

```
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make -C sim
pytest
```

```
cd dashboard
npm install
npm test
cd ..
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

Use two Ubuntu terminals, both inside this repo's folder. The first one runs the backend:

```
source .venv/bin/activate
uvicorn backend.main:app
```

The second one runs the dashboard:

```
cd dashboard
npm run dev
```

Then open http://localhost:5180 in a browser. Press Ctrl+C in each terminal to stop.

### Try the demo

1. Type `30` as the beam angle and press Enter. The radar finds the target at 1500 m.
2. Click module 1 and press **Add drift**. Do the same for modules 2, 6, 9 and 13.
3. Click module 4 and press **Kill module**. Do the same for module 11. The beam peak drops to -2.87 dB.
4. Press **Calibrate**. The drift is repaired and the peak goes back up to -1.16 dB. The dead modules stay dead, so it does not reach 0 dB. The faint line shows the beam before calibration.
5. Click module 8 and press **Heat module**. The Verilog controller switches it off by itself.

### How it works

```
dashboard (React) → backend (FastAPI) → steer → corrections → apply (real Verilog) → simulate → dashboard
```

`steer`, `simulate` and `calibrate` belong to the engine. For now they come from `backend/fake_engine.py`, a simple stand-in, and the dashboard says so at the top. To see every route of the backend, open http://localhost:8000/docs while it runs.

## Tools

Verilog, Verilator, cocotb, GTKWave, Yosys, Python, FastAPI, React, Plotly, Vite

## Files to read

- `CONTEXT.md`: the full idea, plan and phases
- `CONTRACT.md`: the data formats shared with `trm-engine`
- `CLAUDE.md`: instructions for Claude Code

## Licence

MIT
