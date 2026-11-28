import { campusCenter, neighborhoodId } from './campus';
import { statusLevels, type FillLevel } from './statusLevels';
import type { Container, ContainerFilters, DayOfWeek, NeighborhoodReport, OptimizeRoute, ReportMonths, RoutePlan } from './types';

export const apiBaseUrl = process.env.EXPO_PUBLIC_API_URL?.trim();
const dataMode = process.env.EXPO_PUBLIC_DATA_MODE?.trim();
export const previewMode = __DEV__ && (dataMode === 'preview' || (!dataMode && !apiBaseUrl));
export const weekdays = ['Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi'];
let previewRouteSequence = 0;

const containers: Container[] = ([3, 5, 4, 2, 1, 4, 2, 3, 1, 5] as const).map((level, index) => ({
  id: `preview-${index + 1}`,
  neighborhood_id: neighborhoodId,
  code: `IAU-T${String(index + 1).padStart(2, '0')}`,
  lat: campusCenter.lat + (index % 5 - 2) * 0.0004,
  lng: campusCenter.lng + (index < 5 ? -1 : 1) * 0.0004,
  capacity_liters: 800,
  last_fill_level: level,
  last_status_label: statusLevels[level].label,
  last_measured_at: new Date().toISOString(),
}));

const readings = containers.flatMap((container, index) =>
  Array.from({ length: 25 }, (_, week) => ({
    containerId: container.id,
    timestamp: Date.now() - (week * 7 + (index + week) % 7) * 86400000,
    level: container.last_fill_level ?? 1,
  })),
);

export const previewApi = {
  async listContainers(filters: ContainerFilters) {
    return containers.filter((item) => 'neighborhood_id' in filters
      ? item.neighborhood_id === filters.neighborhood_id
      : item.lat >= filters.min_lat && item.lat <= filters.max_lat &&
        item.lng >= filters.min_lng && item.lng <= filters.max_lng);
  },
  async createMeasurement(id: string, level: FillLevel) {
    const index = containers.findIndex((item) => item.id === id);
    if (index < 0) throw new Error('Konteyner bulunamadı.');
    const timestamp = Date.now();
    containers[index] = {
      ...containers[index], last_fill_level: level, last_status_label: statusLevels[level].label,
      last_measured_at: new Date(timestamp).toISOString(),
    };
    readings.push({ containerId: id, timestamp, level });
  },
  async getReport(id: string, months: ReportMonths, dayOfWeek?: DayOfWeek): Promise<NeighborhoodReport> {
    const neighborhood = containers.filter((item) => item.neighborhood_id === id);
    const ids = new Set(neighborhood.map((item) => item.id));
    const cutoff = new Date();
    cutoff.setMonth(cutoff.getMonth() - months);
    const period = readings.filter((item) => ids.has(item.containerId) && item.timestamp >= cutoff.getTime() &&
      (dayOfWeek === undefined || new Date(item.timestamp).getDay() === dayOfWeek));
    function summarize(items: typeof readings) {
      return {
        avg_fill_level: items.length ? items.reduce((sum, item) => sum + item.level, 0) / items.length : 0,
        risky_critical_count: items.filter((item) => item.level >= 4).length,
      };
    }
    return {
      neighborhood_id: id, period_months: months,
      daily_trends: weekdays.flatMap((day_name, day_of_week) => {
        const day = period.filter((item) => new Date(item.timestamp).getDay() === day_of_week);
        return day.length ? [{ day_name, day_of_week, ...summarize(day) }] : [];
      }),
      top_critical_containers: neighborhood.map((item) => ({
        container_id: item.id, code: item.code, ...summarize(period.filter((entry) => entry.containerId === item.id)),
      })).filter((item) => item.risky_critical_count > 0)
        .sort((left, right) => right.risky_critical_count - left.risky_critical_count),
    };
  },
  async optimizeRoute(request: OptimizeRoute): Promise<RoutePlan> {
    const cutoff = new Date();
    cutoff.setMonth(cutoff.getMonth() - 6);
    const history = request.mode === 'historical_prediction'
      ? readings.filter((entry) => entry.timestamp >= cutoff.getTime() &&
          new Date(entry.timestamp).getDay() === request.day_of_week)
      : undefined;
    const ordered_stops = containers.filter((item) => item.neighborhood_id === request.neighborhood_id)
      .flatMap((item) => {
        const priorReadings = history?.filter((entry) => entry.containerId === item.id);
        const score = priorReadings
          ? priorReadings.reduce((sum, entry) => sum + entry.level, 0) / (priorReadings.length || 1)
          : item.last_fill_level;
        return score && score >= request.min_fill_level
          ? [{ ...item, container_id: item.id, fill_level: Math.round(score) as FillLevel }]
          : [];
      }).sort((left, right) => right.fill_level - left.fill_level)
      .map((stop, index) => ({ ...stop, order: index + 1 }));
    return {
      route_id: ordered_stops.length ? `preview-route-${++previewRouteSequence}` : null,
      ordered_stops,
      total_distance_meters: 0,
      estimated_duration_seconds: 0,
      route_geometry: {
        type: 'LineString',
        coordinates: ordered_stops.length
          ? [request.start_location, ...ordered_stops].map(({ lng, lat }) => [lng, lat])
          : [],
      },
      message: ordered_stops.length ? 'Örnek rota çizgisi' : 'Seçilen eşiğe uygun konteyner yok.',
    };
  },
};
