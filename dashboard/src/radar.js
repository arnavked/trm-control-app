// Talks to the backend. Every answer is the complete new state.
//
// Requests go one after another, so the screen and the backend always agree.
// While the angle slider moves, only the newest angle waits in line.

export function createRadar({ onState, onError, request = (...args) => fetch(...args) }) {
  let line = Promise.resolve();
  let nextSteer = null;

  function send(path, options) {
    line = line.then(async () => {
      try {
        onState(await call(request, path, options()), nextSteer !== null);
      } catch (error) {
        onError(error.message, nextSteer !== null);
      }
    });
    return line;
  }

  const post = (path, body) => send(path, () => postOptions(body));

  return {
    load: () => send("/api/state", () => ({})),
    steer(aim) {
      const alreadyWaiting = nextSteer !== null;
      nextSteer = aim;
      if (alreadyWaiting) return line;
      return send("/api/steer", () => {
        const newest = nextSteer;
        nextSteer = null;
        return postOptions(newest);
      });
    },
    changeModule: (id, changes) => post(`/api/modules/${id}`, changes),
    calibrate: () => post("/api/calibrate"),
    reset: () => post("/api/reset"),
  };
}

function postOptions(body) {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  };
}

async function call(request, path, options) {
  let response, data;
  try {
    response = await request(path, options);
    data = await response.json();
  } catch {
    throw new Error("The backend does not answer. Is uvicorn running in the other terminal?");
  }
  if (!response.ok) throw new Error(data.detail);
  return data;
}
