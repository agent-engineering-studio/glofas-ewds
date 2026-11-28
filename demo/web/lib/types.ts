// The answers of demo/api.py, as the page reads them. A null is "not known":
// never zero, never "low".

export type Failed = { error: string };

export type StoredPlace = {
  id: string;
  name: string;
  lon: number;
  lat: number;
  has_river: boolean;
  history_to: string | null;
  history_age_days: number | null;
  forecast_run: string | null;
  forecast_age_days: number | null;
};

export type Places = { today: string; count: number; default: string | null; places: StoredPlace[] };

export type Where = { id: string; name: string; lon: number; lat: number };

/** The official flows of the river cell, by return period in years: "2", "5", "20". */
export type Thresholds = Record<string, number | null> | null;

export type TrustLevel = "good" | "fair" | "poor" | "none";

export type Seen = { known_floods: number; seen: number };

export type Trust = {
  level: TrustLevel;
  river_size: string;
  reasons: { key: string; text: string }[];
  track_record: {
    river_size: string;
    known_floods: number;
    seen: number;
    by_kind: { long?: Seen; flash?: Seen };
    measured_on: string;
  } | null;
};

export type River = {
  place: Where;
  river: {
    cell_lon: number;
    cell_lat: number;
    distance_km: number | null;
    two_year_flow_m3s: number | null;
    in_the_cell_of_the_place: boolean;
    flow_of_the_cell_of_the_place_m3s: number | null;
  } | null;
  thresholds_m3s: Thresholds;
  thresholds_source: string | null;
  trust: Trust;
  note: string;
};

export type Discharge = {
  place: Where;
  day: string | null;
  m3s: number | null;
  age_days: number | null;
  history: {
    from: string;
    to: string;
    days: number;
    min_m3s: number | null;
    median_m3s: number | null;
    max_m3s: number | null;
  } | null;
  share_of_days_below: number | null;
  reference_q90_m3s: number | null;
  ratio_to_reference: number | null;
  return_period_years: number | null;
  /** True: below the 2-year flow. Null, with no return period: it could not be said. */
  below_two_year_flow?: boolean | null;
  thresholds_m3s: Thresholds;
  source: string | null;
  fetched: string | null;
  note: string;
};

export type ForecastDay = {
  day: string;
  control_m3s: number | null;
  min_m3s: number | null;
  median_m3s: number | null;
  max_m3s: number | null;
};

export type Forecast = {
  place: Where;
  run: string | null;
  age_days: number | null;
  peak_m3s: number | null;
  peak_day: string | null;
  return_period_years: number | null;
  /** True: below the 2-year flow. Null, with no return period: it could not be said. */
  below_two_year_flow?: boolean | null;
  thresholds_m3s: Thresholds;
  ensemble: {
    level: string;
    level_m3s: number | null;
    members: number;
    members_over: number;
    share: number | null;
  } | null;
  persistence: { earlier_runs: number; runs_in_a_row: number | null; note: string } | null;
  days: ForecastDay[];
  source: string | null;
  fetched: string | null;
  note: string;
};

export type HistoryDay = { day: string; m3s: number | null };

export type Credit = { what: string; who: string; url: string };

export type PlaceData = {
  today: string;
  river: River;
  discharge: Discharge | null;
  forecast: Forecast | null;
  history_days: HistoryDay[];
  credits: Credit[];
};
