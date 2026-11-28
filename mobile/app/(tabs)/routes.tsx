import { Choice, Icon } from '../../src/shared/controls';
import { neighborhoodId } from '../../src/shared/campus';
import { useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { getLocation } from '../../src/features/status-entry/location';
import { mobileApi } from '../../src/shared/api';
import { previewMode, weekdays } from '../../src/shared/preview';
import { ui, palette } from '../../src/shared/styles';
import type { DayOfWeek, OptimizeRoute } from '../../src/shared/types';
import { useAppStore } from '../../src/store/useAppStore';

const thresholds = [
  { value: 3, label: 'Orta+' },
  { value: 4, label: 'Riskli ve Kritik' },
  { value: 5, label: 'Sadece Kritik' },
] as const;
const days = [1, 2, 3, 4, 5, 6, 0] as const;

export default function RoutesScreen() {
  const router = useRouter();
  const activeRoute = useAppStore((state) => state.activeRoute);
  const setActiveRoute = useAppStore((state) => state.setActiveRoute);
  const [threshold, setThreshold] = useState<3 | 4 | 5>(4);
  const [mode, setMode] = useState<OptimizeRoute['mode']>('realtime');
  const [day, setDay] = useState<DayOfWeek>(1);
  const route = useMutation({
    mutationFn: async () => {
      const base = {
        neighborhood_id: neighborhoodId, min_fill_level: threshold, start_location: await getLocation(),
      };
      return mobileApi.optimizeRoute(mode === 'realtime' ? { ...base, mode } : { ...base, mode, day_of_week: day });
    },
    onSuccess: (result) => {
      setActiveRoute(result);
    },
  });
  return (
    <ScrollView contentContainerStyle={ui.screen}>
      <Text style={ui.title}>Toplama rotası</Text>
      <Text style={ui.subtitle}>Doluluk eşiği</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {thresholds.map((option) => (
          <Choice key={option.value} title={option.label} disabled={route.isPending}
            color={threshold === option.value ? '#15803D' : '#475569'} onPress={() => setThreshold(option.value)} />
        ))}
      </View>
      <Text style={ui.subtitle}>Hesaplama modu</Text>
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <Choice title="Anlık" disabled={route.isPending} outlined selected={mode === 'realtime'} onPress={() => setMode('realtime')} />
        <Choice title="6 Aylık Geçmiş" disabled={route.isPending} outlined selected={mode === 'historical_prediction'} onPress={() => setMode('historical_prediction')} />
      </View>
      {mode === 'historical_prediction' && <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {days.map((option) => <Choice key={option} title={['Paz', 'Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt'][option]}
          accessibilityLabel={weekdays[option]} disabled={route.isPending}
          outlined selected={day === option} onPress={() => setDay(option)} />)}
      </View>}
      {!activeRoute && <View style={[ui.card, { flexDirection: 'row', alignItems: 'center', padding: 22 }]}>
        <Icon name="routes" color={palette.green} size={40} />
        <Text style={[ui.caption, { flex: 1 }]}>Beşyol / İAÜ T Blok{previewMode ? ' · Örnek rota' : ''}</Text>
      </View>}
      <Choice style={{ minHeight: 49 }} title={route.isPending ? 'Rota hesaplanıyor…' : 'Rota oluştur'} disabled={route.isPending}
        onPress={() => { setActiveRoute(null); route.mutate(); }} />
      {route.isError && <Text>{route.error.message}</Text>}
      {activeRoute && <>
        <Text style={ui.subtitle}>{activeRoute.ordered_stops.length} durak</Text>
        {!!activeRoute.message && <Text>{activeRoute.message}</Text>}
        {!previewMode && <Text>{(activeRoute.total_distance_meters / 1000).toFixed(1)} km · {Math.ceil(activeRoute.estimated_duration_seconds / 60)} dk</Text>}
        {activeRoute.ordered_stops.map((stop) => (
          <Text key={stop.container_id}>{stop.order}. {stop.code}</Text>
        ))}
        {activeRoute.ordered_stops.length > 0 && activeRoute.route_geometry.coordinates.length > 1 &&
          <Choice title="Haritada göster" onPress={() => router.navigate('/map')} />}
      </>}
    </ScrollView>
  );
}
