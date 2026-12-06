import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HourlyDemand } from "../api";
import { formatHour, formatMw } from "../format";

/** Tomorrow's hourly demand forecast: one series, so the title names it (no legend). */
export function DemandChart({ hours }: { hours: HourlyDemand[] }) {
  const data = hours.map((h) => ({ hour: formatHour(h.hour_start), demand: h.demand_mw }));
  return (
    <figure className="chart">
      <figcaption>Forecast residual demand by hour (MW)</figcaption>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis
            dataKey="hour"
            stroke="var(--axis)"
            tick={{ fill: "var(--text-secondary)" }}
            interval={2}
          />
          <YAxis
            stroke="var(--axis)"
            tick={{ fill: "var(--text-secondary)" }}
            tickFormatter={(v: number) => `${(v / 1000).toFixed(1)}k`}
            domain={["auto", "auto"]}
            width={40}
          />
          <Tooltip formatter={(v) => [formatMw(Number(v)), "Demand"]} />
          <Line
            type="monotone"
            dataKey="demand"
            stroke="var(--series-1)"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 5 }}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </figure>
  );
}
