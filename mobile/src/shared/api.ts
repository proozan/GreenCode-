import axios from 'axios';
import { supabase } from './supabase';
import { statusLevels, type FillLevel } from './statusLevels';
import type {
  Container, ContainerFilters, DayOfWeek, NeighborhoodReport, NewContainer,
  OptimizeRoute, ReportMonths, RoutePlan,
} from './types';

const api = axios.create({ baseURL: process.env.EXPO_PUBLIC_API_URL, timeout: 20000 });

api.interceptors.request.use(async (config) => {
  if (!config.baseURL) {
    throw new Error('Mobil .env dosyasına EXPO_PUBLIC_API_URL ekleyin.');
  }
  const session = await supabase?.auth.getSession();
  const token = session?.data.session?.access_token;
  if (!token) {
    throw new Error('Devam etmek için giriş yapın.');
  }
  config.headers.set('Authorization', `Bearer ${token}`);
  return config;
});

export const mobileApi = {
  async listContainers(filters: ContainerFilters, signal?: AbortSignal) {
    const { data } = await api.get<{ containers: Container[] }>('/api/v1/containers', {
      params: filters, signal,
    });
    return data.containers;
  },
  async createContainer(payload: NewContainer) {
    await api.post('/api/v1/containers', payload);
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
    return data;
  },
};
