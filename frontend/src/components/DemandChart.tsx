import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";
import type { NameType, ValueType } from "recharts/types/component/DefaultTooltipContent";
import type { HourlyDemand } from "../api";
import { formatHour, formatMw } from "../format";

function DemandTooltip({ active, payload, label }: TooltipContentProps<ValueType, NameType>) {
  if (!active || !payload?.length) return null;
  return (
    <div className="chart-tooltip">
      {label}: {formatMw(Number(payload[0].value))}
    </div>
  );
}

/** Tomorrow's hourly demand forecast: one series, so the title names it (no legend). */
export function DemandChart({ hours }: { hours: HourlyDemand[] }) {
  const data = hours.map((h) => ({ hour: formatHour(h.hour_start), demand: h.demand_mw }));
  return (
    <figure className="card chart">
      <figcaption>Forecast residual demand by hour (MW)</figcaption>
      <ResponsiveContainer width="100%" height={280}>
        <AreaChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 8 }}>
          <defs>
            <linearGradient id="demandFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.35} />
              <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis
            dataKey="hour"
            stroke="var(--axis)"
            tick={{ fill: "var(--text-secondary)", fontSize: 12 }}
            tickLine={false}
            interval={2}
          />
          <YAxis
            stroke="var(--axis)"
            tick={{ fill: "var(--text-secondary)", fontSize: 12 }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v: number) => `${(v / 1000).toFixed(1)}k`}
            domain={["auto", "auto"]}
            width={40}
          />
          <Tooltip content={DemandTooltip} cursor={{ stroke: "var(--axis)" }} />
          <Area
            type="monotone"
            dataKey="demand"
            stroke="var(--series-1)"
            strokeWidth={2.5}
            fill="url(#demandFill)"
            dot={false}
            activeDot={{ r: 5, stroke: "var(--cream-50)", strokeWidth: 2 }}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </figure>
  );
}
