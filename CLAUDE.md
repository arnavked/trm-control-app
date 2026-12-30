# Instructions for Claude Code: `trm-control-app` (Person B)

This repo is the Verilog controller and web application of a simulated 16-module X-band radar. The user is **Person B**. Person A builds the radar engine in a separate repo, and both are merged later.

Before any work, read:
@CONTEXT.md
@CONTRACT.md

## Rules

- Work only on the phase the user names. If they don't name one, find the first unticked phase in CONTEXT.md and confirm it.
- Show a short plan before writing code.
- `CONTRACT.md` is read-only. If it seems wrong or unclear, stop and tell the user to discuss it with Person A.
- Keep the names, units and function signatures exactly as in the contract.
- Build only Person B's part. Keep `fake_engine.py` simple. No real radar physics or calibration maths.
- Only `backend/engine_adapter.py` may import or call an engine.
- The PA and LNA must never be on together. Any change to the switching logic needs a test that checks every clock cycle.
- `apply()` must run the real Verilog through Verilator. Never replace it with Python logic.
- Verilog must be synthesizable: no delays, no accidental latches.
- Use only free, open-source tools. Ask before adding a dependency that CONTEXT.md does not list.
- Write tests with each feature. Never loosen a check value to make a test pass.
- Say a phase is done only after running its tests and meeting its "Done when" line.
- Explain things in simple words. The user is learning and must be able to explain this project.
- Commit or push only when the user asks.

## Commands

- Install: `pip install -e ".[dev]"`
- Test: `pytest`
