from dataclasses import dataclass
import logging
import math
from typing import Protocol
import httpx

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MatrixResult:
    distances_m: list[list[int]]
    durations_s: list[list[int]]
    is_fallback: bool = False


@dataclass(frozen=True)
class DirectionsResult:
    coordinates: list[list[float]]  # [[lng, lat], ...]
    distance_m: int
    duration_s: int
    is_fallback: bool = False


class MatrixProvider(Protocol):
    async def get_distance_duration_matrix(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> MatrixResult: ...

    async def get_directions_linestring(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> DirectionsResult: ...


def _haversine_road_meters(p1: tuple[float, float], p2: tuple[float, float]) -> int:
    """Estimate urban driving distance in meters from two (lng, lat) points (~1.30x winding factor)."""
    lng1, lat1 = p1
    lng2, lat2 = p2
    if lng1 == lng2 and lat1 == lat2:
        return 0
    r_earth = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    straight_m = 2.0 * r_earth * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return max(1, int(round(straight_m * 1.30)))


class HaversineMatrixProvider:
    """Zero-cost local fallback provider (~30 km/h urban speed = 8.33 m/s)."""

    AVERAGE_SPEED_MPS = 8.33

    async def get_distance_duration_matrix(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> MatrixResult:
        n = len(coords_lng_lat)
        distances: list[list[int]] = []
        durations: list[list[int]] = []
        for i in range(n):
            dist_row: list[int] = []
            dur_row: list[int] = []
            for j in range(n):
                d = _haversine_road_meters(coords_lng_lat[i], coords_lng_lat[j])
                dist_row.append(d)
                dur_row.append(0 if d == 0 else max(1, int(round(d / self.AVERAGE_SPEED_MPS))))
            distances.append(dist_row)
            durations.append(dur_row)
        return MatrixResult(distances_m=distances, durations_s=durations, is_fallback=True)

    async def get_directions_linestring(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> DirectionsResult:
        total_dist = 0
        for idx in range(len(coords_lng_lat) - 1):
            total_dist += _haversine_road_meters(coords_lng_lat[idx], coords_lng_lat[idx + 1])
        total_dur = 0 if total_dist == 0 else max(1, int(round(total_dist / self.AVERAGE_SPEED_MPS)))
        return DirectionsResult(
            coordinates=[[float(lng), float(lat)] for lng, lat in coords_lng_lat],
            distance_m=total_dist,
            duration_s=total_dur,
            is_fallback=True,
        )


class OpenRouteServiceMatrixProvider:
    """OpenRouteService v2 Matrix & GeoJSON Directions adapter (strictly [lng, lat])."""

    def __init__(self, api_key: str, base_url: str = "https://api.heigit.org/openrouteservice") -> None:
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")

    async def get_distance_duration_matrix(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> MatrixResult:
        url = f"{self._base_url}/v2/matrix/driving-car"
        headers = {
            "Authorization": self._api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "locations": [[lng, lat] for lng, lat in coords_lng_lat],
            "metrics": ["distance", "duration"],
            "units": "m",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        raw_distances = data["distances"]
        raw_durations = data["durations"]
        distances_m = [
            [0 if val is None else int(round(float(val))) for val in row]
            for row in raw_distances
        ]
        durations_s = [
            [0 if val is None else int(round(float(val))) for val in row]
            for row in raw_durations
        ]
        return MatrixResult(distances_m=distances_m, durations_s=durations_s, is_fallback=False)

    async def get_directions_linestring(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> DirectionsResult:
        url = f"{self._base_url}/v2/directions/driving-car/geojson"
        headers = {
            "Authorization": self._api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "coordinates": [[lng, lat] for lng, lat in coords_lng_lat],
            # -1: bina içi GPS koordinatlarını bile en yakın gerçek araç yoluna otomatik oturtur
            "radiuses": [-1] * len(coords_lng_lat),
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        feature = data["features"][0]
        coordinates = feature["geometry"]["coordinates"]
        summary = feature.get("properties", {}).get("summary", {})
        distance_m = int(round(float(summary.get("distance", 0.0))))
        duration_s = int(round(float(summary.get("duration", 0.0))))
        return DirectionsResult(
            coordinates=[[float(pt[0]), float(pt[1])] for pt in coordinates],
            distance_m=distance_m,
            duration_s=duration_s,
            is_fallback=False,
        )


class OsrmPublicDirectionsProvider:
    """Free OpenStreetMap OSRM street-routing fallback so routes still follow real roads."""

    BASE_URL = "https://router.project-osrm.org"

    async def get_directions_linestring(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> DirectionsResult:
        coord_str = ";".join(f"{lng},{lat}" for lng, lat in coords_lng_lat)
        url = f"{self.BASE_URL}/route/v1/driving/{coord_str}"
        params = {"overview": "full", "geometries": "geojson"}
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
        route = data["routes"][0]
        coords = route["geometry"]["coordinates"]
        return DirectionsResult(
            coordinates=[[float(pt[0]), float(pt[1])] for pt in coords],
            distance_m=int(round(float(route.get("distance", 0.0)))),
            duration_s=int(round(float(route.get("duration", 0.0)))),
            is_fallback=False,
        )


class ResilientMatrixProvider:
    """Uses OpenRouteService -> OSRM real streets -> Haversine offline fallback."""

    def __init__(self, ors_api_key: str, ors_base_url: str) -> None:
        self._ors_key = ors_api_key.strip()
        self._ors = OpenRouteServiceMatrixProvider(self._ors_key, ors_base_url) if self._ors_key else None
        self._osrm = OsrmPublicDirectionsProvider()
        self._fallback = HaversineMatrixProvider()

    async def get_distance_duration_matrix(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> MatrixResult:
        if self._ors is not None:
            try:
                return await self._ors.get_distance_duration_matrix(coords_lng_lat)
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                logger.warning("ORS matrix hatası, yedek hesaplamaya geçiliyor: %s", exc)
        return await self._fallback.get_distance_duration_matrix(coords_lng_lat)

    async def get_directions_linestring(
        self, coords_lng_lat: list[tuple[float, float]]
    ) -> DirectionsResult:
        if self._ors is not None:
            try:
                return await self._ors.get_directions_linestring(coords_lng_lat)
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                logger.warning("ORS directions hatası, OSRM gerçek sokak rotasına geçiliyor: %s", exc)
            try:
                return await self._osrm.get_directions_linestring(coords_lng_lat)
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                logger.warning("OSRM directions hatası, çevrimdışı yedeğe geçiliyor: %s", exc)
        return await self._fallback.get_directions_linestring(coords_lng_lat)
