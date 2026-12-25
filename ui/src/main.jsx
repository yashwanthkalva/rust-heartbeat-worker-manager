import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const TIMER = 10; // seconds, the same as in k8s.yaml
const LIMIT = 30; // seconds, the same as MAX_STUCK in app.py
const APPS = { python: "Python", java: "Java", rust: "Rust" };

function App() {
  const [state, setState] = useState(null);

  useEffect(() => {
    const refresh = () =>
      fetch("/api/state").then((reply) => reply.json()).then(setState, () => setState(null));
    refresh();
    const timer = setInterval(refresh, 500);
    return () => clearInterval(timer);
  }, []);

  if (!state) return <main>Waiting for dashboard.py...</main>;
  const button = (goal, text) => (
    <button disabled={!!state.running} onClick={() => fetch(`/api/run/${goal}`, { method: "POST" })}>
      {text}
    </button>
  );

  return (
    <main>
      <header>
        <h1>Small Rust, Big Impact</h1>
        <p>Keeps going. Runs fast. Stays light.</p>
      </header>
      {state.error && <p className="error">Something went wrong: {state.error}</p>}

      <section className="wide">
        <h2>Python gets stuck. Who keeps the worker?</h2>
        <p>Each heartbeat keeps saying "I still need my worker". Silent for {TIMER} s, and it is deleted.</p>
        {Object.entries(APPS).map(([app, name]) => (
          <Timer key={app} name={name} left={state.seconds_left && state.seconds_left[app]} />
        ))}
        <footer>
          {button("keep", "Make Python busy")}
          {button("free", "Freeze Python for too long")}
          <strong>{story(state)}</strong>
        </footer>
      </section>

      <section>
        <h2>Speed</h2>
        <p>Find the nearest of 5,000 drivers for 2,000 orders</p>
        <Bars rows={state.speed} show={(value) => `${value.toFixed(3)} s`} />
        {state.speed_more.length > 0 && <p>100 times more orders, without Python</p>}
        <Bars rows={state.speed_more} show={(value) => `${value.toFixed(2)} s`} />
        <footer>
          {button("speed", "Run the calculation")}
          <strong>{state.running === "speed" ? state.step : speedResult(state)}</strong>
        </footer>
      </section>

      <section>
        <h2>Memory</h2>
        <p>Extra memory for the heartbeats of 50 apps</p>
        <Bars rows={state.memory} show={(value) => `${value.toLocaleString("en")} MB`} />
        <footer>
          {button("memory", "Measure 50 apps")}
          <strong>{state.running === "memory" ? state.step : memoryResult(state)}</strong>
        </footer>
      </section>
    </main>
  );
}

/** One sentence that tells the audience what is happening. */
function story(state) {
  const seconds = Math.round(state.stuck_seconds ?? 0);
  if (state.running === "keep") return state.step || `Python has been stuck for ${seconds} s`;
  if (state.running === "free") {
    if (state.step) return state.step;
    return seconds <= LIMIT
      ? `Python stuck for ${seconds} s: Rust keeps the worker, up to ${LIMIT} s`
      : `Python stuck for ${seconds} s: past the limit, Rust lets go`;
  }
  if (state.free) return `Rust let go after ${state.free} s, so a frozen app can't hold a worker forever`;
  if (state.keep) {
    const kept = Object.keys(APPS).filter((app) => state.keep[app] === "kept");
    return `Kept their worker: ${kept.map((app) => APPS[app]).join(" and ") || "nobody"}`;
  }
  return "";
}

const find = (rows, name) => rows.find((row) => row.name === name)?.value;

function speedResult({ speed, speed_more }) {
  if (speed_more.length < 2) return "";
  const python = Math.round(find(speed, "Python") / find(speed, "Rust"));
  const java = (find(speed_more, "Java") / find(speed_more, "Rust")).toFixed(1);
  return `Rust: ${python}× faster than plain Python, ${java}× faster than Java in this test`;
}

function memoryResult({ memory }) {
  if (memory.length < 4) return "";
  const times = Math.round(find(memory, "separate Python program") / find(memory, "Rust module"));
  return `The Python thread goes silent when Python is stuck. Of the rest, Rust needs ${times}× less than the next best`;
}

function Timer({ name, left }) {
  if (left === null) return <Row name={`${name} heartbeat`} share={0}><span className="pill">No connection</span></Row>;
  const lost = left === undefined;
  return (
    <Row name={`${name} heartbeat`} share={lost ? 0 : left / TIMER}>
      <span className={lost ? "pill bad" : "pill good"}>
        {lost ? "✗ Worker deleted" : `✓ ${Math.ceil(left)} s left`}
      </span>
    </Row>
  );
}

function Bars({ rows, show }) {
  const longest = Math.max(...rows.map((row) => row.value));
  return rows.map((row) => (
    <Row key={row.name} name={row.name} share={row.value / longest}>{show(row.value)}</Row>
  ));
}

function Row({ name, share, children }) {
  return (
    <div className={name.startsWith("Rust") ? "row rust" : "row"}>
      <span className="name">{name}</span>
      <span className="track">
        <span className="bar" style={{ width: `${share * 100}%` }} />
      </span>
      <span className="value">{children}</span>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
