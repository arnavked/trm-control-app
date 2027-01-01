import { useState } from "react";

export default function Controls({ aim, corrected, onSteer, onCalibrate, onReset }) {
  const [typed, setTyped] = useState(null); // null: the box shows the current angle

  function useTyped(event) {
    event.preventDefault();
    if (typed) onSteer({ ...aim, angle_deg: Number(typed) });
    setTyped(null);
  }

  return (
    <section className="card controls">
      <form className="angle" onSubmit={useTyped} noValidate>
        <label htmlFor="angle">Beam angle</label>
        <input
          id="angle"
          type="range"
          min="-60"
          max="60"
          step="0.5"
          value={aim.angle_deg}
          onChange={(event) => onSteer({ ...aim, angle_deg: Number(event.target.value) })}
        />
        <input
          type="number"
          aria-label="Beam angle in degrees, from -60 to 60"
          step="0.5"
          value={typed ?? aim.angle_deg}
          onChange={(event) => setTyped(event.target.value)}
          onBlur={useTyped}
        />
        <span>degrees</span>
      </form>
      <fieldset className="mode">
        <legend>Mode</legend>
        {[
          ["rx", "Listen (rx)"],
          ["tx", "Send (tx)"],
        ].map(([mode, label]) => (
          <label key={mode}>
            <input
              type="radio"
              name="mode"
              checked={aim.mode === mode}
              onChange={() => onSteer({ ...aim, mode })}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <div className="buttons">
        <button type="button" className="main" onClick={onCalibrate}>
          Calibrate
        </button>
        <button type="button" onClick={onReset}>
          Reset
        </button>
      </div>
      <p className="note">
        {corrected
          ? "Corrections are in use. If a module's drift changes, calibrate again."
          : "No corrections in use. Calibrate repairs drift, but not dead modules."}
      </p>
    </section>
  );
}
