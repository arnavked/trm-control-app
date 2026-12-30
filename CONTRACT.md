# CONTRACT.md: the agreement between Person A and Person B

**Contract version: 1**

This file must be **exactly the same** in `trm-engine` and `trm-control-app`. It is the only thing the two repos share until the merge. If code and contract disagree, the contract wins.

**To change it:** both people agree, both repos get the same new file, and if a field, meaning or limit changed, `version` goes up by 1. Claude Code must never edit this file on its own.

---

## 1. Fixed values

| Item | Value |
|---|---|
| Frequency | 10 GHz |
| Speed of light | 299 792 458 m/s |
| Modules | 16, in one straight line, IDs 0 to 15 |
| Spacing | 0.015 m |
| Phase code | whole number 0 to 63, one step = 5.625° |
| Attenuator code | whole number 0 to 31, one step = 0.5 dB, 0 = no reduction |
| Steering limits | -60° to +60° |
| Units | degrees, dB, °C, metres |
| Python | 3.12 |
| Licence | MIT in both repos |

**Direction rule:** stand behind the array and look the way it points. Module 0 is at the far left. 0° is straight ahead and positive angles are to the right.

**Phase rule:** this formula decides the sign, so use it exactly.

```
step_deg      = 360 * 0.015 * sin(angle) * 10e9 / 299792458
phase_code[n] = round(n * step_deg / 5.625) mod 64

pattern(θ)    = | Σ amplitude[n] * exp( j * (phase[n] - n * 2π * 0.015 * sin(θ) * 10e9 / 299792458) ) | / 16
```

`phase[n]` is in radians: the code times 5.625°, plus any phase error of that module.

## 2. Data formats

Python functions pass plain dictionaries with these exact names. Every `modules` list has **16 entries, in ID order**. The examples show one entry to stay short.

### Settings: what each module is told to do

```json
{
  "version": 1,
  "mode": "rx",
  "modules": [
    {"id": 0, "phase_code": 0, "atten_code": 0, "enabled": true}
  ]
}
```

`mode` is `"tx"` (sending) or `"rx"` (listening).

### Scene: the test situation

```json
{
  "version": 1,
  "seed": 1,
  "targets": [
    {"range_m": 1500, "angle_deg": 30, "snr_db": 20}
  ],
  "modules": [
    {"id": 0, "temp_c": 45, "phase_error_deg": 0, "gain_error_db": 0, "dead": false}
  ]
}
```

- `seed`: a whole number. The same seed and inputs always give the same result.
- `targets`: 0 to 5 entries. Range is 1000 to 14000 m, angle is -60 to 60.
- `snr_db`: how clear the echo is after processing, when all 16 modules are healthy and the beam points at the target.
- `temp_c`: 0 to 150.
- **Default scene:** seed 1, one target exactly as above, and all modules as above.

### Result: what the radar saw

```json
{
  "version": 1,
  "angles_deg": [-90.0, -89.5],
  "pattern_db": [-60.0, -58.2],
  "targets": [{"range_m": 1500, "angle_deg": 30}],
  "modules": [{"id": 0, "temp_c": 45, "status": "ok"}]
}
```

- `angles_deg`: always 361 values, from -90 to 90 in steps of 0.5.
- `pattern_db`: 361 values. 0 dB is the peak of a perfect array with all 16 modules on, no attenuation, pointing at 0°. The lowest allowed value is -60.
- `targets`: what was **detected**, not a copy of the scene. `angle_deg` is where the beam's peak was pointing. In `tx` mode this list is empty. In `rx` mode, assume the pulse was already sent with the same beam direction.
- `temp_c`: copied from the scene.
- `status`: the engine's own judgement:
  - `"dead"`: the module gives no signal because it is broken
  - `"drift"`: phase error above 15° or gain error above 1.5 dB, in either direction
  - `"ok"`: anything else
- A module switched off by the controller is **not** `"dead"`. The app sees that from `enabled: false` in the settings returned by `apply()`.

### Corrections: how to repair the settings

```json
{
  "version": 1,
  "modules": [
    {"id": 0, "phase_offset": 0, "atten_offset": 0}
  ]
}
```

- `phase_offset`: whole number, -32 to 31
- `atten_offset`: whole number, 0 to 31
- Dead modules get 0 and 0.

**How to use them** (B's backend does this before calling `apply()`):

```
new phase_code = (phase_code + phase_offset) mod 64
new atten_code = min(31, atten_code + atten_offset)
```

## 3. Functions

### Provided by A, package `trm_engine`

```python
from trm_engine import steer, simulate, calibrate

steer(angle_deg: float, mode: str) -> settings      # all modules enabled, atten_code 0
simulate(settings: dict, scene: dict) -> result     # a module with enabled=false adds no signal
calibrate(scene: dict) -> corrections
```

### Provided by B, package `trm_controller`

```python
from trm_controller import apply

apply(settings: dict, temps_c: list[float]) -> settings   # temps_c has 16 values, in ID order
```

`apply()` returns the settings that the Verilog really used:

- Each call starts from a controller reset.
- Codes come back unchanged.
- A module at **85 °C or hotter** comes back with `enabled: false`.
- A module that was sent with `enabled: false` stays `false`.

### Rules for all four

- Wrong input (missing field, wrong count, value out of range) raises `ValueError` with a clear message.
- Never change the dictionaries passed in. Return new ones.
- No printing, no files written, no network.

## 4. How it all runs after the merge

```
steer() → add corrections (if calibrated) → apply() → simulate() → dashboard
```

"Calibrate" calls `calibrate(scene)`, saves the corrections, and runs the chain again.

## 5. Shared check values

Both repos must have tests for the rows they can check.

| Check | Expected | Who |
|---|---|---|
| `steer(30, ...)` phase codes | 0, 16, 32, 48, repeating | A, and B's fake engine |
| `steer(-30, ...)` phase codes | 0, 48, 32, 16, repeating | A, and B's fake engine |
| `steer(20, ...)` phase codes | 0, 11, 22, 33, 44, 55, 2, 13, 24, 35, 46, 56, 3, 14, 25, 36 | A, and B's fake engine |
| Perfect array at 30° | peak at 30.0°, 0.0 dB (within 0.1) | A |
| Perfect array, highest side leak | about 13.2 dB below the peak | A |
| Two dead modules (4 and 11) at 30° | peak drops by 1.16 dB (within 0.1) | A |
| `apply()`, module 3 at 85 °C | module 3 `enabled: false`, others unchanged | B |
| `apply()`, module 3 at 84 °C | nothing changes | B |

"Side leak" means the highest pattern value outside the main beam, where `|sin(θ) - sin(beam angle)| > 0.157`. The pattern checks assume simple antennas that radiate equally in all directions.
