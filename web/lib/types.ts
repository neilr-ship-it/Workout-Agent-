export type Recommendation = {
  day: string;
  recommended_session_type: string;
  recommended_duration_min: number;
  primary_window_start: string | null;
  primary_window_end: string | null;
  secondary_window_start: string | null;
  secondary_window_end: string | null;
  weather_note: string | null;
  reasoning_bullets: string[];
  features_json: Record<string, unknown>;
  decision_trace_json: string[];
  confidence: number;
};

export type RefreshResponse = {
  day: string;
  strava_new_activities: number;
  calendar_busy_blocks: number;
  weather_periods: number;
};

export type Settings = {
  timezone: string;
  home_lat: number | null;
  home_lon: number | null;
  day_start_local: string;
  day_end_local: string;
  buffer_minutes: number;
  min_workout_minutes: number;
  morning_bias_weight: number;
  precip_threshold: number;
  wind_threshold_mph: number;
  preferred_calendars_json: string[];
};

export type IntegrationStatus = {
  google_connected: boolean;
  strava_connected: boolean;
};
