import type { DailyHistory } from "../api";
import { formatMw } from "../format";

/** Recent days from the warehouse. A table, because the history has gaps that a
 * chart would hide or interpolate across. */
export function HistoryTable({ days }: { days: DailyHistory[] }) {
  const newestFirst = [...days].reverse();
  return (
    <div className="card table-wrap">
      <table className="history">
        <caption>Recent days in the Eskom data</caption>
        <thead>
          <tr>
            <th scope="col">Date</th>
            <th scope="col">Peak demand</th>
            <th scope="col">Breakdowns (avg)</th>
            <th scope="col">Load-shedding hours</th>
            <th scope="col">Highest stage (est.)</th>
          </tr>
        </thead>
        <tbody>
          {newestFirst.map((day) => (
            <tr key={day.date_day}>
              <td>{day.date_day}</td>
              <td>{formatMw(day.peak_residual_demand_mw)}</td>
              <td>{formatMw(day.avg_unplanned_outage_mw)}</td>
              <td>{day.has_supply_data ? day.load_shedding_hours : "no data"}</td>
              <td>{day.has_supply_data ? day.max_estimated_stage : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
