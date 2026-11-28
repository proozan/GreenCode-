Bu proje ECO_ROUTE monoreposudur ve 2 kişi paralel çalışıyoruz. Ben YALNIZCA MOBİL geliştiricisiyim.

KESİN SINIR KURALLARI:
1. YALNIZCA mobile/ klasörü içinde dosya oluştur, oku ve düzenle.
2. backend/ klasörüne, kök dizindeki .gitignore ve README.md dosyalarına ASLA dokunma, backend kodu yazma veya değiştirme.
3. Teknoloji yığını: React Native, Expo (TypeScript + Expo Router), Axios, TanStack Query, Zustand, react-native-maps (CARTO Voyager UrlTile), expo-location, react-native-gifted-charts. Fotoğraf çekme, kamera veya görsel yükleme YOKTUR.

KİLİTLİ API VE VERİ SÖZLEŞMESİ (Alan adlarını backend ekibiyle ortak olduğu için ASLA değiştirme):
- API adresi mobile/.env içindeki EXPO_PUBLIC_API_URL değişkeninden okunur; URL'leri asla koda sabit (hardcode) yazma.
- Aktif Supabase oturumu varsa canlı isteğe Bearer başlığı eklenir. Oturumsuz istekler doğrudan API’ye gönderilir.
- Doluluk seviyeleri (fill_level -> status_label -> Renk):
  1 -> "empty" (Boş, #15803D)
  2 -> "low" (Az Dolu, #65A30D)
  3 -> "medium" (Orta, #EAB308)
  4 -> "risky" (Riskli, #F97316)
  5 -> "critical" (Kritik, #DC2626)
- Haftanın günleri (day_of_week): 0=Pazar, 1=Pazartesi ... 6=Cumartesi.
- Backend Endpoint'leri (yalnızca bu URL ve alan adlarını kullan):
  1) GET /api/v1/containers -> { containers: [{ id, neighborhood_id, code, lat, lng, capacity_liters, last_fill_level, last_status_label, last_measured_at }] }
  2) POST /api/v1/measurements <- { container_id, fill_level, status_label, note }
  3) GET /api/v1/reports/neighborhood/{neighborhood_id}?months=1|3|6 -> { neighborhood_id, period_months, daily_trends, top_critical_containers }
  4) POST /api/v1/routes/optimize <- { neighborhood_id, min_fill_level, mode, day_of_week, start_location: { lat, lng } }
     -> { route_id, total_distance_meters, estimated_duration_seconds, ordered_stops, route_geometry: { type: "LineString", coordinates: [[lng, lat], ...] }, message }
- DİKKAT: route_geometry.coordinates GeoJSON formatında [lng, lat] gelir; haritada <Polyline> çizerken { latitude: c[1], longitude: c[0] } olarak dönüştür.

Her adımda sadece mobile/ içi çalış.

## Mobil uygulamayı çalıştırma

1. Bu klasörde `npm ci` çalıştır.
2. `npm start` ile Expo'yu başlat ve QR kodunu SDK 58 ile uyumlu Expo Go sürümünde aç.
3. Yerel `.env` dosyasında telefonun erişebileceği `EXPO_PUBLIC_API_URL` değerini ayarla. Expo Go’da örnek verilere geçmek için `EXPO_PUBLIC_DATA_MODE=preview` ayarını kullan.
4. Mevcut Supabase oturumunu kullanmak için isteğe bağlı olarak projenin URL ve anon anahtarını mobil ortam değişkenlerine ekle.
5. Harita İAÜ T Blok merkezinde CARTO Voyager ile açılır. Sağlayıcı anahtarını `EXPO_PUBLIC_CARTO_API_KEY` ile tanımlayabilirsin.

Beşyol / İAÜ T Blok mahalle kimliği `11111111-1111-1111-1111-111111111111` olarak sabittir. Liste ve harita mevcut konteynerleri API’den alır. Ölçüm kaydı için listeden konteyneri ve doluluk seviyesini seç.
