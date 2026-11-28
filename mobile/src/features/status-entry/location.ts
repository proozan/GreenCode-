import * as Location from 'expo-location';
import { campusCenter } from '../../shared/campus';
import { previewMode } from '../../shared/preview';
import type { Coordinates } from '../../shared/types';

export async function getLocation(): Promise<Coordinates> {
  if (previewMode) return campusCenter;
  const permission = await Location.requestForegroundPermissionsAsync();
  if (permission.status !== 'granted') {
    throw new Error('Rota başlangıcını belirlemek için konum izni verin.');
  }
  const { coords } = await Location.getCurrentPositionAsync();
  return { lat: coords.latitude, lng: coords.longitude };
}
