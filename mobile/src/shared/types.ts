import type { FillLevel, StatusLabel } from './statusLevels';

export type Coordinates = { lat: number; lng: number };
export type DayOfWeek = 0 | 1 | 2 | 3 | 4 | 5 | 6;
export type ReportMonths = 1 | 3 | 6;

export type NewContainer = Coordinates & {
  neighborhood_id: string;
  code: string;
  capacity_liters: number;
};

export type Container = NewContainer & {
  id: string;
  last_fill_level: FillLevel | null;
  last_status_label: StatusLabel | null;
  last_measured_at: string | null;
};

export type ContainerFilters =
  | { neighborhood_id: string }
  | { min_lat: number; min_lng: number; max_lat: number; max_lng: number };

export type OptimizeRoute = {
  neighborhood_id: string;
  min_fill_level: FillLevel;
  start_location: Coordinates;
} & (
  | { mode: 'realtime'; day_of_week?: null }
  | { mode: 'historical_prediction'; day_of_week: DayOfWeek }
);

export type RoutePlan = {
  route_id: string | null;
  total_distance_meters: number;
  estimated_duration_seconds: number;
  ordered_stops: unknown[];
  route_geometry: {
    type: 'LineString';
    coordinates: [longitude: number, latitude: number][];
  } | null;
  message?: string | null;
};

export type NeighborhoodReport = {
  neighborhood_id: string;
  period_months: ReportMonths;
  daily_trends: unknown[];
  top_critical_containers: unknown[];
};
