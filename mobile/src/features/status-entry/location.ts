import * as Location from 'expo-location';
import type { Container, Coordinates } from '../../shared/types';

export async function getLocation(): Promise<Coordinates> {
  const permission = await Location.requestForegroundPermissionsAsync();
  if (permission.status !== 'granted') {
    throw new Error('Yakındaki konteynerleri görmek için konum izni verin.');
  }
  const { coords } = await Location.getCurrentPositionAsync();
  return { lat: coords.latitude, lng: coords.longitude };
}

export function getNearbyBounds({ lat, lng }: Coordinates) {
  const latitudeDelta = 0.01;
  const longitudeDelta = latitudeDelta / Math.max(0.01, Math.cos(lat * Math.PI / 180));
  return {
    min_lat: Math.max(-90, lat - latitudeDelta),
    max_lat: Math.min(90, lat + latitudeDelta),
    min_lng: Math.max(-180, lng - longitudeDelta),
    max_lng: Math.min(180, lng + longitudeDelta),
  };
}

export function nearestContainer(position: Coordinates, containers: Container[]) {
  const radians = Math.PI / 180;
  let nearest: Container | undefined;
  let nearestDistance = Infinity;
  for (const container of containers) {
    const latitude = (container.lat - position.lat) * radians;
    const longitude = (container.lng - position.lng) * radians;
    const distance = Math.sin(latitude / 2) ** 2 + Math.sin(longitude / 2) ** 2 *
      Math.cos(container.lat * radians) * Math.cos(position.lat * radians);
    if (distance < nearestDistance) {
      nearest = container;
      nearestDistance = distance;
    }
  }
  return nearest;
}
