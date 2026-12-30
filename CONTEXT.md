# CONTEXT.md: Person B, `trm-control-app`

This file holds the full project idea, my role, my phases and the merge plan. Exact data formats are in `CONTRACT.md`.

## 1. The idea

We are building an **open-source X-band radar TR module design and test platform**. In simple words, it is a virtual radar on a laptop. We design its parts, connect them in software, control them, break them and repair them.

It joins four ideas into one chain, where each part feeds the next:

1. **Circuit design:** filter, power divider, antenna and one circuit board
2. **Digital twin:** a Python copy of the TR module, and an array of 16 of them
3. **Controller:** Verilog logic that sets and protects every module
4. **Calibration:** software that finds faults and corrects them

A web dashboard shows everything.

### Our limits

- Two people, two laptops, no hardware
- Only free and open-source tools
- Everything goes on GitHub
- All results come from simulation. Every README must say so clearly.

### Decisions already made

- 16 modules at 10 GHz, in one line, 15 mm apart
- 6-bit phase shifter and 5-bit attenuator
- We design one circuit board, not sixteen
- PA and LNA numbers come from published datasheets, not our own designs
- Two separate repos now, merged into a third repo at the end
- Get a simple version working first, then improve it
- **Left out unless we finish early:** chip layout with OpenLane, and deep learning with PyTorch

## 2. The basics in easy words

**Radar** sends a radio pulse and listens for the echo. An echo after 10 microseconds means the object is about 1.5 km away.

**A TR module (transmit/receive module, TRM)** sits behind each antenna. It makes the outgoing signal strong, then picks up the weak echo.

| Part | What it does |
|---|---|
| Power amplifier (PA) | The loudspeaker. Boosts the outgoing signal. |
| Low-noise amplifier (LNA) | The sensitive ear. Boosts the echo and adds little noise. |
| T/R switch | Chooses between sending and listening. |
| Phase shifter | Shifts the wave's timing slightly. This steers the beam. |
| Attenuator | A volume knob that only turns down. |

**Why 16 modules?** Their waves add up strongly in one direction. Changing each module's phase moves that direction, so the beam turns without any moving parts.

**Other words we use**

- **dB:** a way to compare signal sizes. -3 dB is about half the power.
- **Main beam:** the direction where the signal is strongest.
- **Side leak (side lobe):** signal going in unwanted directions. Lower is better.
- **S-parameters:** a table of how much signal passes through a part, or bounces back, at each frequency.
- **Digital twin:** a software copy of a real device, including its flaws.
- **Drift:** a module's phase or gain slowly moving away from the correct value.
- **Fake part:** a small stand-in for the other person's work, used until the merge.

### One complete example

The user enters **30°**:

1. The engine calculates that each module needs about 90° more phase than its neighbour.
2. One phase step is 5.625°, so 90° is 16 steps.
3. The modules get codes 0, 16, 32, 48, then 0 again, and so on.
4. The Verilog controller applies the codes, and turns off any module that is too hot.
5. The digital twin adds up the 16 waves.
6. The dashboard shows a beam at 30° and any target found there.

## 3. The whole system and who owns what

```
Dashboard (B)
    │
Backend (B) ──► steer()     (A)   which phase each module needs
    │      ──► apply()      (B)   the Verilog controller sets it safely
    │      ──► simulate()   (A)   the digital twin shows what happens
    │      ──► calibrate()  (A)   works out the repair
    ▼
Dashboard (B)
```

| | Person A | Person B |
|---|---|---|
| Role | RF and radar engine | Controller and application |
| Repo | `trm-engine` | `trm-control-app` |
| Builds | TR module model, array, circuits, board, radar processing, calibration, fault detection | Verilog controller, its tests, Python bridge, backend, dashboard |
| Fake part used | Controller that returns settings unchanged | Engine that returns a simple made-up beam |
| Main tools | Python, NumPy, SciPy, scikit-rf, scikit-learn, Qucs-S, openEMS, KiCad | Verilog, Verilator, cocotb, GTKWave, Yosys, FastAPI, React, Plotly |

**We stay independent.** Neither person needs the other's code before the merge. `CONTRACT.md` is the only shared thing, and it is identical in both repos.

## 4. My job: Person B

I build the **controller** and the **application**. The controller is Verilog logic that sets every module safely. The application is the backend and the web dashboard. I deliver one function for the merge, `apply()`, and the full app.

**Not my job:** radio physics, radar processing, calibration maths and circuit design. My fake engine stays simple. I must not turn it into a real one.

### My repo

```
trm-control-app/
├── CLAUDE.md  CONTEXT.md  CONTRACT.md  README.md  LICENSE
├── pyproject.toml
├── rtl/                      Verilog files
├── sim/                      Verilator C++ program used by the bridge
├── trm_controller/
│   ├── __init__.py           exports apply
│   ├── contract.py           constants and input checks
│   └── bridge.py             runs the Verilog from Python
├── backend/
│   ├── main.py               FastAPI routes
│   ├── engine_adapter.py     the ONLY file that calls the engine
│   └── fake_engine.py        my stand-in for A's part
├── dashboard/                React app
├── examples/                 example JSON files
└── tests/                    cocotb and Python tests
```

## 5. My phases

Finish and commit one phase before starting the next. Tick the boxes as you go.

### B0. Setup
- [x] Create the repo, folders, licence and `pyproject.toml`
- [x] Write `contract.py`: the constants and input checks from `CONTRACT.md`
- [x] Install Verilator, cocotb, GTKWave and Yosys. Check cocotb's documentation for the Verilator version it needs, because the one in Ubuntu's package list can be too old.
- [x] Add GitHub Actions to run the tests on every push
- **Done when:** good input passes, bad input raises `ValueError`, one tiny cocotb test runs, and Actions is green

### B1. Basic controller
- [x] Receive one 16-bit SPI message per module (SPI mode 0, highest bit first):

| Bits | 15 to 12 | 11 to 6 | 5 to 1 | 0 |
|---|---|---|---|---|
| Meaning | module ID | phase code | attenuator code | enable |

- [x] Hold new values in waiting registers, then update all 16 modules together on a `load` signal
- **Example:** module 3, phase 48, attenuator 0, enabled = `0x3C01`
- **Done when:** all 16 modules hold the correct values, and nothing changes before `load`

### B2. Safe switching
- [x] Build the sequence: transmit → everything off → receive → everything off → transmit
- [x] Keep everything off for 10 clock cycles between modes. At our 50 MHz clock that is 200 ns.
- **Most important rule of the project:** the PA and LNA must never be on together, because the strong outgoing signal could destroy the LNA.
- **Done when:** a test that checks every clock cycle proves this, including mode changes at random times and a reset in the middle

### B3. Protection
- [ ] Give the controller one 8-bit temperature input per module, in whole °C
- [ ] Switch a module off at 85 °C or hotter, and keep it off until reset
- [ ] Ignore messages that are not exactly 16 bits long, and raise an error signal
- [ ] After reset, everything is off
- **Done when:** a hot module turns off while the other 15 keep working, and a bad message changes nothing
- **Swap example files with Person A now**

### B4. Full testing
- [ ] Write cocotb tests with at least 1000 random commands, compared with a simple Python model
- [ ] Look at the signals in GTKWave and save one picture for the README
- [ ] Run Yosys to check the design can become real logic gates, with no accidental latches
- **Done when:** GitHub Actions runs all of this and passes

### B5. Python bridge
- [ ] Write a small C++ program around the Verilator model. It resets the controller, sends 16 real SPI messages, sets temperatures and mode, and prints the final state.
- [ ] Write `apply()` in Python to run that program
- [ ] Round temperatures **down** to whole °C, so 84.9 stays on and 85.0 switches off
- [ ] Give a clear error if the program is not built or fails
- **Done when:** B's `apply()` check values in contract section 5 pass, using the real Verilog

### B6. Backend
- [ ] Write `fake_engine.py` with `steer()`, `simulate()` and `calibrate()`. `steer()` uses the real contract formula. `simulate()` returns a simple bump at the beam angle, the scene's targets if they are within 5° of it, and the simple status rule. `calibrate()` returns corrections that cancel the scene's phase errors.
- [ ] Put every engine call in `engine_adapter.py`
- [ ] Build these routes:

| Route | What it does |
|---|---|
| `GET /api/state` | Everything the dashboard needs |
| `POST /api/steer` | Set the angle and mode |
| `POST /api/scene` | Replace the scene |
| `POST /api/modules/{id}` | Change one module: dead, temperature or drift |
| `POST /api/calibrate` | Calculate corrections and use them |
| `POST /api/reset` | Back to the default scene, 0°, `rx`, no corrections |

- [ ] Every change runs the full chain from contract section 4 and returns the new state
- [ ] Turn `ValueError` into a clear 422 response
- **Done when:** all routes are tested with the fake engine and the real `apply()`

### B7. Dashboard and release
- [ ] Beam plot (Plotly), with the beam before calibration shown as a faint line
- [ ] Target display showing range and angle
- [ ] Grid of 16 modules showing: ok, drift, dead, or off because it is hot. Use text or icons as well as colour.
- [ ] Angle control, "Kill module", "Heat module" and "Calibrate" buttons, and Reset
- [ ] Show clearly when the app is using the fake engine
- [ ] Finish the README and tag `v1.0`
- **Done when:** the full demo works with the fake engine, and a new person can run it from the README alone

## 6. What to learn first

Basic Verilog (registers, clocks, state machines) → SPI → cocotb → FastAPI → React

## 7. How to work with Claude Code

1. Open Claude Code inside this repo folder. It reads `CLAUDE.md` by itself.
2. Work on **one phase per session**. Start with this prompt:

   > Read CONTEXT.md and CONTRACT.md. We are doing phase __ only. Show me a short plan first, and wait for my OK.

3. After the code is written, ask:

   > Run the tests and show me the results. Explain the main parts in simple words so I can explain them myself.

4. Check the "Done when" line yourself, tick the boxes in this file, commit and push.
5. Start a new session for the next phase.

**On Windows:** use WSL2 with Ubuntu for Python, Verilator, cocotb and Yosys. KiCad and Qucs-S can run directly on Windows.

## 8. The merge

One person does this after both repos have a `v1.0` tag. The new repo is `trm-platform`.

1. Create the repo with one first commit (a README is enough).
2. Check that both copies of `CONTRACT.md` are identical. Stop if they are not.
3. Bring in both repos and keep their history:

   ```
   git subtree add --prefix=engine <trm-engine URL> v1.0
   git subtree add --prefix=control-app <trm-control-app URL> v1.0
   ```

4. Move one `CONTRACT.md` to the top folder and delete the two copies.
5. Install both Python packages in one environment.
6. In `control-app/backend/engine_adapter.py`, import the real `trm_engine` instead of the fake one.
7. Run A's tests again with B's real `apply()` in place of `fake_controller.py`.
8. Run all tests from both sides.
9. Run the final demo below, then write the new README.

### Final demo

1. Steer to 30° and find the target at 1500 m.
2. Add drift to a few modules and kill modules 4 and 11. The beam gets worse.
3. Press Calibrate. The drift is repaired, and the damage from the dead modules is partly reduced.
4. Heat one module to 90 °C. The controller switches it off by itself.

## 9. Rules that prevent merge trouble

- Test example JSON files against the contract on every push.
- Swap example files after phases A3 and B3, and run them through your own input checks.
- Never copy the other person's code into your repo.
- Never change the contract alone.
- If something in the contract is unclear, ask the other person. Do not guess.
- Be honest in every README: this is a simulation, and nothing was built or measured.
