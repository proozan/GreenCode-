import axios from 'axios';
import { getAccessToken } from './session';
import { apiBaseUrl, previewApi, previewMode } from './preview';
import { statusLevels, type FillLevel } from './statusLevels';
import type {
  Container, ContainerFilters, DayOfWeek, NeighborhoodReport,
  OptimizeRoute, ReportMonths, RoutePlan,
} from './types';

const api = axios.create({ baseURL: apiBaseUrl, timeout: 20000 });

api.interceptors.request.use(async (config) => {
  if (!config.baseURL) {
    throw new Error('Mobil .env dosyasına EXPO_PUBLIC_API_URL ekleyin.');
  }
  const token = await getAccessToken().catch(() => null);
  if (token) config.headers.set('Authorization', `Bearer ${token}`);
  return config;
});

api.interceptors.response.use(undefined, (error: unknown) => {
  if (!axios.isAxiosError<{ detail?: unknown }>(error) || axios.isCancel(error)) throw error;

  const response = error.response;
  if (!response) throw new Error('API’ye ulaşılamadı. Sunucunun çalıştığını ve telefonun API adresine erişebildiğini kontrol edin.');
  if (response.status === 401 || response.status === 403) {
    throw new Error(`Sunucu isteğe izin vermedi (HTTP ${response.status}).`);
  }
  const detail = response.data?.detail;
  if (typeof detail === 'string' && detail) throw new Error(detail);
  if (Array.isArray(detail)) {
    const messages = detail.flatMap((entry: { msg?: unknown } | null) =>
      typeof entry?.msg === 'string' ? [entry.msg] : []);
    if (messages.length) throw new Error(messages.join(' · '));
  }
  throw new Error(`API isteği başarısız oldu (HTTP ${response.status}).`);
});

const liveApi = {
  async listContainers(filters: ContainerFilters, signal?: AbortSignal) {
    const { data } = await api.get<{ containers: Container[] }>('/api/v1/containers', {
      params: filters, signal,
    });
    return data.containers;
  },
  async createMeasurement(containerId: string, level: FillLevel, note?: string) {
    await api.post('/api/v1/measurements', {
      container_id: containerId, fill_level: level, status_label: statusLevels[level].label, note,
    });
  },
  async getReport(id: string, months: ReportMonths, dayOfWeek?: DayOfWeek, signal?: AbortSignal) {
    const { data } = await api.get<NeighborhoodReport>(`/api/v1/reports/neighborhood/${encodeURIComponent(id)}`, {
      params: { months, day_of_week: dayOfWeek }, signal,
    });
    return data;
  },
  async optimizeRoute(payload: OptimizeRoute) {
    const { data } = await api.post<RoutePlan>('/api/v1/routes/optimize', payload);
    return { ...data, ordered_stops: [...data.ordered_stops].sort((left, right) => left.order - right.order) };
  },
};

export const mobileApi: typeof liveApi = previewMode ? previewApi : liveApi;
