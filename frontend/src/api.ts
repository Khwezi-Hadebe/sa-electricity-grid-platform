// Types mirror the FastAPI response models in src/gridplatform/api/schemas.py.

export interface HourlyDemand {
  hour_start: string;
  demand_mw: number;
}

export interface TomorrowForecast {
  forecast_date: string;
  is_for_tomorrow: boolean;
  load_shedding_probability: number;
  will_load_shed: boolean;
  answer: string;
  peak_demand_mw: number;
  latest_data_hour: string;
  generated_at: string;
  hourly_demand: HourlyDemand[];
}

export interface DailyHistory {
  date_day: string;
  peak_residual_demand_mw: number | null;
  avg_unplanned_outage_mw: number | null;
  load_shedding_hours: number | null;
  max_estimated_stage: number | null;
  has_supply_data: boolean;
}

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const fetchTomorrow = () => getJson<TomorrowForecast>("/api/forecast/tomorrow");

export const fetchHistory = (days = 60) => getJson<DailyHistory[]>(`/api/history?days=${days}`);
