import { LOOKS, moduleActions, moduleViews } from "./modules.js";

export default function ModuleGrid({ state, selected, onSelect, onChange }) {
  return (
    <section className="card">
      <div className="module-head">
        <h2>Modules</h2>
        <div className="buttons" role="group" aria-label={`Change module ${selected}`}>
          <span>Module {selected}:</span>
          {moduleActions(state.scene.modules[selected]).map(({ label, changes }) => (
            <button key={label} type="button" onClick={() => onChange(selected, changes)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="modules">
        {moduleViews(state).map((module) => (
          <button
            key={module.id}
            type="button"
            className="module"
            aria-pressed={module.id === selected}
            onClick={() => onSelect(module.id)}
          >
            <span className="module-name">Module {module.id}</span>
            <span className="module-state">
              <span className={`icon ${module.look}`} aria-hidden="true">
                {LOOKS[module.look].icon}
              </span>
              {LOOKS[module.look].label}
            </span>
            <span className="module-facts">
              {module.temp_c} °C, phase {module.phase_code}
            </span>
            {module.corrected && <span className="module-facts">corrected</span>}
          </button>
        ))}
      </div>
      <p className="note">
        Pick a module, then change it. The Verilog controller switches a module off at 85 °C. Phase is the code the
        controller set, from 0 to 63. “Corrected” means calibration changed that code.
      </p>
    </section>
  );
}
