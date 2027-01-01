import Plotly from "plotly.js-basic-dist-min";
import { useEffect, useRef } from "react";
import { beamFigure, peak } from "./beam.js";

export default function BeamPlot({ state }) {
  const box = useRef(null);

  useEffect(() => {
    const { data, layout } = beamFigure(state);
    Plotly.react(box.current, data, layout, { responsive: true, displayModeBar: false });
  }, [state]);

  const now = peak(state.result.angles_deg, state.result.pattern_db);
  const before = state.pattern_before_db && peak(state.result.angles_deg, state.pattern_before_db);
  return (
    <section className="card">
      <h2>Beam</h2>
      <p>
        Peak <strong>{now.db.toFixed(2)} dB</strong> at <strong>{now.angle}°</strong>
        {before && <>, before calibration {before.db.toFixed(2)} dB</>}
      </p>
      <div ref={box} className="plot" role="img" aria-label="Beam strength at every angle from -90 to 90 degrees" />
      <p className="note">0 dB is the peak of a perfect array with all 16 modules working. Lower is weaker.</p>
    </section>
  );
}
