// Turns the backend's state into what the module grid shows.

export const NORMAL_TEMP_C = 45;
export const HOT_TEMP_C = 90;
export const DRIFT_DEG = 60;

export const LOOKS = {
  ok: { icon: "✓", label: "ok" },
  drift: { icon: "≈", label: "drift" },
  dead: { icon: "✕", label: "dead" },
  hot: { icon: "▲", label: "off, too hot" },
};

export function moduleViews(state) {
  return state.result.modules.map(({ id, temp_c, status }) => {
    const { enabled, phase_code } = state.settings.modules[id];
    const fix = state.corrections?.modules[id];
    return {
      id,
      temp_c,
      phase_code,
      // The engine says dead, drift or ok. Only the controller knows that it switched a module off.
      look: status === "dead" ? "dead" : enabled ? status : "hot",
      corrected: Boolean(fix && (fix.phase_offset || fix.atten_offset)),
    };
  });
}

// What the three buttons do to a module: cause the fault, or undo it if it is there.
export function moduleActions(module) {
  return [
    module.dead
      ? { label: "Revive module", changes: { dead: false } }
      : { label: "Kill module", changes: { dead: true } },
    module.temp_c > NORMAL_TEMP_C
      ? { label: "Cool module", changes: { temp_c: NORMAL_TEMP_C } }
      : { label: "Heat module", changes: { temp_c: HOT_TEMP_C } },
    module.phase_error_deg
      ? { label: "Remove drift", changes: { phase_error_deg: 0 } }
      : { label: "Add drift", changes: { phase_error_deg: DRIFT_DEG } },
  ];
}
