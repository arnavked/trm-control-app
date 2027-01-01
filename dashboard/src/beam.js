// Prepares the beam plot: the highest points, and the figure for Plotly.

const BLUE = "#257de0";
const FAINT = "#8d99a6";
const INK = "#191919";
const INK_SOFT = "#5c6670";
const GRID = "#e8ebee";

export function peak(angles, pattern) {
  const db = Math.max(...pattern);
  return { db, angle: angles[pattern.indexOf(db)] };
}

export function beamFigure(state) {
  const { angles_deg, pattern_db } = state.result;
  const line = (name, y, color, width) => ({
    name,
    x: angles_deg,
    y,
    mode: "lines",
    line: { color, width },
    hovertemplate: "%{y:.2f} dB",
  });

  const data = [line("Now", pattern_db, BLUE, 2.5)];
  if (state.pattern_before_db) {
    data.unshift(line("Before calibration", state.pattern_before_db, FAINT, 2));
  }

  const axis = { gridcolor: GRID, zeroline: false, ticklabelstandoff: 6 };
  const layout = {
    margin: { l: 56, r: 16, t: 56, b: 48 },
    font: { family: "system-ui, sans-serif", size: 13, color: INK_SOFT },
    paper_bgcolor: "#ffffff",
    plot_bgcolor: "#ffffff",
    hovermode: "x unified",
    hoverlabel: { font: { color: INK } },
    showlegend: data.length > 1,
    legend: { orientation: "h", x: 0, y: 1.1, yanchor: "bottom", traceorder: "reversed" },
    uirevision: "keep the user's zoom",
    xaxis: {
      ...axis,
      title: { text: "Angle (degrees)" },
      range: [-90, 90],
      dtick: 30,
      hoverformat: ".1f",
      ticksuffix: "°",
    },
    yaxis: { ...axis, title: { text: "Beam strength (dB)" }, range: [-30, 3], dtick: 10 },
    shapes: [
      {
        type: "line",
        x0: state.angle_deg,
        x1: state.angle_deg,
        yref: "paper",
        y0: 0,
        y1: 1,
        layer: "below",
        line: { color: INK_SOFT, width: 1.5, dash: "6px,4px" },
      },
    ],
    annotations: [
      {
        x: state.angle_deg,
        yref: "paper",
        y: 1,
        yanchor: "bottom",
        showarrow: false,
        text: `steered to ${state.angle_deg}°`,
      },
    ],
  };
  return { data, layout };
}
