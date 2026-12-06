import { useEffect, useState } from "react";
import { fetchHistory, fetchTomorrow, type DailyHistory, type TomorrowForecast } from "./api";
import { AnswerCard } from "./components/AnswerCard";
import { DemandChart } from "./components/DemandChart";
import { HistoryTable } from "./components/HistoryTable";

type State =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; forecast: TomorrowForecast; history: DailyHistory[] };

export default function App() {
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    Promise.all([fetchTomorrow(), fetchHistory(14)])
      .then(([forecast, history]) => setState({ status: "ready", forecast, history }))
      .catch((error: Error) => setState({ status: "error", message: error.message }));
  }, []);

  return (
    <>
      <header className="hero">
        <div className="hero__inner">
          <p className="hero__eyebrow">
            <span className="hero__pulse" aria-hidden="true" />
            SA Electricity Grid Platform
          </p>
          <h1>Load-shedding tomorrow?</h1>
          <p className="subtitle">
            A forecast built on Eskom Data Portal data. A portfolio project, not an official Eskom
            schedule: check Eskom or your municipality for your area's times.
          </p>
        </div>
      </header>

      <main>
        {state.status === "loading" && <p className="card status">Loading forecast…</p>}
        {state.status === "error" && (
          <p className="card status" role="alert">
            Could not load the forecast: {state.message}
          </p>
        )}
        {state.status === "ready" && (
          <>
            <AnswerCard forecast={state.forecast} />
            <DemandChart hours={state.forecast.hourly_demand} />
            <HistoryTable days={state.history} />
          </>
        )}
        <p className="footer">Built by Ziyanda Hadebe with Eskom Data Portal data.</p>
      </main>
    </>
  );
}
