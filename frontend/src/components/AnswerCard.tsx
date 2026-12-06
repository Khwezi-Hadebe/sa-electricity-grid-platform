import type { TomorrowForecast } from "../api";
import { formatLongDate, formatMw, formatPercent, headline, riskLevel } from "../format";

const ICONS = { low: "✓", medium: "!", high: "⚠" } as const;

/** The headline answer. Risk is shown by icon + words, never by colour alone. */
export function AnswerCard({ forecast }: { forecast: TomorrowForecast }) {
  const level = riskLevel(forecast.load_shedding_probability);
  return (
    <section className={`card answer answer--${level}`} aria-live="polite">
      <p className="answer__question">
        Will there be load-shedding on {formatLongDate(forecast.forecast_date)}?
      </p>
      <p className="answer__headline">
        <span className="answer__icon" aria-hidden="true">
          {ICONS[level]}
        </span>
        {headline(forecast.load_shedding_probability)}
      </p>
      <p>{forecast.answer}</p>
      <dl className="answer__facts">
        <div>
          <dt>Chance of load-shedding</dt>
          <dd>{formatPercent(forecast.load_shedding_probability)}</dd>
        </div>
        <div>
          <dt>Forecast peak demand</dt>
          <dd>{formatMw(forecast.peak_demand_mw)}</dd>
        </div>
        <div>
          <dt>Newest Eskom data used</dt>
          <dd>{forecast.latest_data_hour.replace("T", " ").slice(0, 16)}</dd>
        </div>
      </dl>
      {!forecast.is_for_tomorrow && (
        <p className="answer__stale" role="alert">
          This forecast is not for tomorrow: the daily pipeline has not run since{" "}
          {forecast.generated_at.slice(0, 10)}.
        </p>
      )}
    </section>
  );
}
