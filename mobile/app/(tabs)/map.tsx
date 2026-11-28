import { Choice, Icon } from '../../src/shared/controls';
import { campusCenter, neighborhoodId } from '../../src/shared/campus';
import { useQuery } from '@tanstack/react-query';
import { useRef, useState } from 'react';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';
import MapView, { Marker, Polyline, UrlTile } from 'react-native-maps';
import { mobileApi } from '../../src/shared/api';
import { previewMode } from '../../src/shared/preview';
import { palette } from '../../src/shared/styles';
import { statusLevels } from '../../src/shared/statusLevels';
import type { Container } from '../../src/shared/types';
import { useAppStore } from '../../src/store/useAppStore';

const cartoKey = process.env.EXPO_PUBLIC_CARTO_API_KEY?.trim();
const cartoTileUrl = 'https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}@2x.png';
const tileUrl = cartoKey ? `${cartoTileUrl}?key=${encodeURIComponent(cartoKey)}` : undefined;
const mapTheme = [
  { elementType: 'geometry', stylers: [{ color: '#E9E7DF' }] },
  { featureType: 'road', elementType: 'geometry', stylers: [{ color: '#FAF8F3' }] },
  { featureType: 'poi.park', elementType: 'geometry', stylers: [{ color: '#DCE7D1' }] },
  { featureType: 'water', elementType: 'geometry', stylers: [{ color: '#B8CFD6' }] },
  { elementType: 'labels.text.fill', stylers: [{ color: '#666D64' }] },
  { featureType: 'poi', elementType: 'labels.icon', stylers: [{ visibility: 'off' }] },
];

export default function MapScreen() {
  const activeRoute = useAppStore((state) => state.activeRoute);
  const [minLevel, setMinLevel] = useState<0 | 3 | 4 | 5>(0);
  const [showFilters, setShowFilters] = useState(false);
  const [selectedId, setSelectedId] = useState<string>();
  const map = useRef<MapView>(null);
  const containers = useQuery({
    queryKey: ['containers', neighborhoodId],
    queryFn: ({ signal }) => mobileApi.listContainers({ neighborhood_id: neighborhoodId }, signal),
    retry: false,
  });
  const visibleContainers = containers.data?.filter((item) => (item.last_fill_level ?? 0) >= minLevel);
  const selected = visibleContainers?.find((item) => item.id === selectedId);
  const line = activeRoute?.ordered_stops.length
    ? activeRoute.route_geometry.coordinates.map(([longitude, latitude]) => ({ latitude, longitude }))
    : [];
  const routeIds = new Set(activeRoute?.ordered_stops.map((stop) => stop.container_id));
  function pinColor(item: Container) {
    return item.last_fill_level ? statusLevels[item.last_fill_level].color : '#64748B';
  }

  const campusRegion = { latitude: campusCenter.lat, longitude: campusCenter.lng, latitudeDelta: 0.006, longitudeDelta: 0.006 };
  const centerMap = () => map.current?.animateToRegion(campusRegion);
  return (
    <View style={styles.screen}>
      <MapView ref={map} style={StyleSheet.absoluteFill} mapType={tileUrl ? 'none' : 'standard'}
        customMapStyle={tileUrl ? undefined : mapTheme}
        mapPadding={tileUrl ? undefined : { top: 0, right: 0, bottom: 83, left: 0 }}
        initialRegion={campusRegion}>
        {tileUrl && <UrlTile urlTemplate={tileUrl} tileSize={512} maximumZ={20} shouldReplaceMapContent />}
        {visibleContainers?.filter((item) => !routeIds.has(item.id)).map((item) => (
          <Marker key={item.id} coordinate={{ latitude: item.lat, longitude: item.lng }}
            pinColor={pinColor(item)} title={item.code} onPress={() => setSelectedId(item.id)} />
        ))}
        {activeRoute && line.length > 1 && (
          <Polyline key={activeRoute.route_id ?? 'empty'} coordinates={line} strokeColor="#155E75" strokeWidth={5} />
        )}
        {activeRoute?.ordered_stops.map((stop) => (
          <Marker key={`${activeRoute.route_id ?? 'empty'}-${stop.container_id}`} coordinate={{ latitude: stop.lat, longitude: stop.lng }}
            title={`${stop.order}. ${stop.code}`} onPress={() => setSelectedId(stop.container_id)}>
            <Text style={[styles.routePin, { backgroundColor: statusLevels[stop.fill_level]?.color ?? '#155E75' }]}>
              {stop.order}
            </Text>
          </Marker>
        ))}
      </MapView>
      <View style={styles.filters}>
        <Choice outlined title="Mahalle: Beşyol" onPress={centerMap} style={styles.pill} />
        <Choice outlined title={`Doluluk eşiği: ${minLevel ? statusLevels[minLevel].title : 'Tümü'} ⌄`}
          onPress={() => setShowFilters(!showFilters)} style={styles.pill} />
      </View>
      {showFilters && <View style={styles.filterMenu}>
        {([0, 3, 4, 5] as const).map((level) => <Choice key={level}
          title={level ? statusLevels[level].title : 'Tümü'} outlined selected={level === minLevel}
          onPress={() => { setMinLevel(level); setShowFilters(false); }} />)}
      </View>}
      <Pressable accessibilityRole="button" accessibilityLabel="T Blok’a odaklan" onPress={centerMap} style={styles.recenter}>
        <Icon name="center" color={palette.ink} size={26} />
      </Pressable>
      {tileUrl && <View style={styles.attribution}>
        <Text>
          <Text accessibilityRole="link" onPress={() => void Linking.openURL('https://www.openstreetmap.org/copyright')}>
            © OpenStreetMap contributors
          </Text>
          {', '}
          <Text accessibilityRole="link" onPress={() => void Linking.openURL('https://carto.com/attribution/')}>
            © CARTO
          </Text>
        </Text>
      </View>}
      <View style={styles.details}>
        {previewMode && <Text>Örnek konteyner verileri</Text>}
        {activeRoute?.ordered_stops.length === 0 && <Text>{activeRoute.message}</Text>}
        {containers.isFetching && <Text>Konteynerler yükleniyor…</Text>}
        {containers.isError && <>
          <Text>{containers.error.message}</Text>
          <Choice title="Konteynerleri yeniden yükle" onPress={() => void containers.refetch()} />
        </>}
        {containers.isSuccess && !visibleContainers?.length && <Text style={styles.message}>Bu alanda konteyner yok.</Text>}
        {selected && <Text>{selected.code} · {selected.last_fill_level
          ? statusLevels[selected.last_fill_level].title : 'Ölçüm yok'} · {selected.capacity_liters} L</Text>}
        {line.length > 1 && <Choice title="Rotaya odaklan" onPress={() => map.current?.fitToCoordinates(line, {
          edgePadding: { top: 55, left: 45, bottom: 130, right: 45 }, animated: true,
        })} />}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#E7EFE7' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24 },
  details: { position: 'absolute', bottom: 96, left: 14, right: 14, backgroundColor: palette.paper, padding: 16, borderRadius: 18, elevation: 5, gap: 6 },
  attribution: { position: 'absolute', right: 12, top: 58, backgroundColor: palette.paper, padding: 7, borderRadius: 16 },
  filters: { position: 'absolute', top: 10, left: 10, right: 10, flexDirection: 'row', gap: 7 },
  filterMenu: { position: 'absolute', top: 52, right: 10, zIndex: 2, gap: 5, padding: 7, backgroundColor: palette.paper, borderRadius: 12, elevation: 6 },
  pill: { flex: 1, borderRadius: 22, elevation: 4, paddingHorizontal: 6 },
  recenter: { position: 'absolute', bottom: 245, right: 15, width: 53, height: 53, borderRadius: 27,
    backgroundColor: palette.paper, justifyContent: 'center', alignItems: 'center', elevation: 5 },
  message: { fontSize: 17, color: palette.ink, fontWeight: '800' },
  routePin: { color: 'white', textAlign: 'center', minWidth: 28, borderRadius: 14, padding: 4, fontWeight: '800' },
});
