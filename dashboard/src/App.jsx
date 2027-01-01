import { useEffect, useState } from "react";
import BeamPlot from "./BeamPlot.jsx";
import Controls from "./Controls.jsx";
import EngineNote from "./EngineNote.jsx";
import ModuleGrid from "./ModuleGrid.jsx";
import TargetDisplay from "./TargetDisplay.jsx";
import { createRadar } from "./radar.js";

export default function App() {
  const [state, setState] = useState(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(0);
  const [wanted, setWanted] = useState(null); // where the user is steering, until the backend answers

  const [radar] = useState(() =>
    createRadar({
      onState(newState, moreSteering) {
        setState(newState);
        setError("");
        if (!moreSteering) setWanted(null);
      },
      onError(message, moreSteering) {
        setError(message);
        if (!moreSteering) setWanted(null);
      },
    }),
  );
  useEffect(() => {
    radar.load();
  }, [radar]);

  function steer(aim) {
    setWanted(aim);
    radar.steer(aim);
  }

  return (
    <main>
      <header>
        <h1>TRM control</h1>
        <p>A simulated X-band radar with 16 modules. Nothing here was built or measured.</p>
      </header>
      {state && <EngineNote fake={state.fake_engine} />}
      {error && (
        <div className="error" role="alert">
          <p>{error}</p>
          {!state && (
            <button type="button" onClick={radar.load}>
              Try again
            </button>
          )}
        </div>
      )}
      {state && (
        <>
          <Controls
            aim={wanted ?? { angle_deg: state.angle_deg, mode: state.mode }}
            corrected={state.corrections !== null}
            onSteer={steer}
            onCalibrate={radar.calibrate}
            onReset={radar.reset}
          />
          <div className="views">
            <BeamPlot state={state} />
            <TargetDisplay state={state} />
          </div>
          <ModuleGrid state={state} selected={selected} onSelect={setSelected} onChange={radar.changeModule} />
        </>
      )}
    </main>
  );
}
