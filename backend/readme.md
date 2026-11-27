Bu proje ECO_ROUTE monoreposudur ve 2 kişi paralel çalışıyoruz. Ben YALNIZCA BACKEND geliştiricisiyim.

KESİN SINIR KURALLARI:
1. YALNIZCA `backend/` klasörü içinde dosya oluştur, oku ve düzenle.
2. `mobile/` klasörüne, kök dizindeki `.gitignore` ve `README.md` dosyalarına ASLA dokunma, değişiklik önerme.
3. Teknoloji yığını: Python 3.11+, FastAP I (Router / Service / Repository katmanları), Supabase (PostgreSQL + PostGIS + Auth JWT), OpenRouteService Matrix/Directions API ve Google OR-Tools. Fotoğraf çekme, AI görüntü işleme veya görsel depolama YOKTUR.

KİLİTLİ API VE VERİ SÖZLEŞMESİ (Alan adlarını mobil ekiple ortak olduğu için ASLA değiştirme):
- Doluluk seviyeleri (`fill_level` -> `status_label`):
  1 -> "empty", 2 -> "low", 3 -> "medium", 4 -> "risky", 5 -> "critical"
- Haftanın günleri (`day_of_week`): 0=Pazar, 1=Pazartesi ... 6=Cumartesi.
- Auth: Tüm korumalı endpoint'ler `Authorization: Bearer <supabase_access_token>` başlığını `SUPABASE_JWT_SECRET` ile doğrular.
- Endpoint'ler ve zorunlu alan adları:
  1) GET /api/v1/containers (query: neighborhood_id veya min_lat, min_lng, max_lat, max_lng)
     -> { "containers": [{ id, neighborhood_id, code, lat, lng, capacity_liters, last_fill_level, last_status_label, last_measured_at }] }
  2) POST /api/v1/containers
     <- { neighborhood_id, code, lat, lng, capacity_liters }
  3) POST /api/v1/measurements
     <- { container_id, fill_level, status_label, note }
     -> { id, container_id, fill_level, status_label, day_of_week, measured_at }
     (Kayıt sonrası BackgroundTasks ile o mahallenin route_plans önbelleğini temizle.)
  4) GET /api/v1/reports/neighborhood/{neighborhood_id}?months=1|3|6&day_of_week=...
     -> { neighborhood_id, period_months, daily_trends: [{ day_of_week, day_name, avg_fill_level, risky_critical_count }], top_critical_containers: [{ container_id, code, avg_fill_level, risky_critical_count }] }
  5) POST /api/v1/routes/optimize
     <- { neighborhood_id, min_fill_level, mode ("realtime" | "historical_prediction"), day_of_week, start_location: { lat, lng } }
     -> { route_id, total_distance_meters, estimated_duration_seconds, ordered_stops: [{ order, container_id, code, lat, lng, fill_level }], route_geometry: { type: "LineString", coordinates: [[lng, lat], ...] }, message }

CORS tüm origin'lere (geliştirmede `*`) açık olmalı. Her adımda sadece `backend/` içi çalış.