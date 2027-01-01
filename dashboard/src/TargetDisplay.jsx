// A fan seen from above: the radar is at the bottom and 0° is straight up.
const CENTRE_X = 170;
const CENTRE_Y = 178;
const RADIUS = 150;
const MAX_RANGE_M = 15000;

export function place(range_m, angle_deg) {
  const r = (range_m / MAX_RANGE_M) * RADIUS;
  const angle = (angle_deg * Math.PI) / 180;
  return { x: CENTRE_X + r * Math.sin(angle), y: CENTRE_Y - r * Math.cos(angle) };
}

function arc(range_m) {
  const r = (range_m / MAX_RANGE_M) * RADIUS;
  const from = place(range_m, -60);
  const to = place(range_m, 60);
  return `M${from.x} ${from.y}A${r} ${r} 0 0 1 ${to.x} ${to.y}`;
}

export default function TargetDisplay({ state }) {
  const found = state.result.targets;
  const hidden = state.scene.targets.length;
  const beamEnd = place(MAX_RANGE_M, state.angle_deg);
  return (
    <section className="card">
      <h2>Targets found</h2>
      <svg viewBox="0 0 340 200" className="fan" role="img" aria-label={`${found.length} targets found`}>
        <path className="fan-area" d={`${arc(MAX_RANGE_M)}L${CENTRE_X} ${CENTRE_Y}Z`} />
        {[5000, 10000, 15000].map((range) => (
          <g key={range}>
            <path className="fan-line" d={arc(range)} />
            <text x={place(range, 60).x + 2} y={place(range, 60).y + 14} textAnchor="middle">
              {range / 1000} km
            </text>
          </g>
        ))}
        {[-60, -30, 0, 30, 60].map((angle) => {
          const end = place(MAX_RANGE_M, angle);
          const label = place(MAX_RANGE_M * 1.08, angle);
          return (
            <g key={angle}>
              <line className="fan-line" x1={CENTRE_X} y1={CENTRE_Y} x2={end.x} y2={end.y} />
              <text x={label.x} y={label.y + 3} textAnchor="middle">
                {angle}°
              </text>
            </g>
          );
        })}
        <line className="fan-beam" x1={CENTRE_X} y1={CENTRE_Y} x2={beamEnd.x} y2={beamEnd.y} />
        {found.map((target, i) => {
          const { x, y } = place(target.range_m, target.angle_deg);
          return (
            <g key={i} className="fan-target">
              <circle cx={x} cy={y} r="8" />
              <text x={x} y={y + 3.5} textAnchor="middle">
                {i + 1}
              </text>
            </g>
          );
        })}
      </svg>
      {found.length > 0 ? (
        <ol className="targets">
          {found.map((target, i) => (
            <li key={i}>
              <strong>{target.range_m} m</strong> at <strong>{target.angle_deg}°</strong>
            </li>
          ))}
        </ol>
      ) : (
        <p>{state.mode === "tx" ? "The radar is sending, so it is not listening for targets." : "Nothing found here."}</p>
      )}
      <p className="note">
        {hidden === 1 ? "There is 1 target" : `There are ${hidden} targets`} in this test scene. Steer the beam to look
        around.
      </p>
    </section>
  );
}
