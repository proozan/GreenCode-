# ECO_ROUTE — Akıllı Atık Takip ve Rota Optimizasyonu Mobil Uygulaması (Genel Teknik Dokümantasyon)

## 1. Proje Özeti ve Amaç
Bu dokümantasyon, **ECO_ROUTE** projesinin tek doğruluk kaynağı (Single Source of Truth) niteliğindeki genel teknik mimarisini tanımlar. Sistem, saha görevlilerinin veya kullanıcıların mobil uygulama üzerinden çöp konteynerlerinin doluluk durumunu 5 seviyeli hazır seçeneklerle (**Boş, Az Dolu, Orta, Riskli, Kritik**) tek dokunuşla bildirmesini, bu kayıtları konum ve tarih bazlı analiz ederek 6 aylık gün bazlı trend raporları üretmesini ve mahalle bazında belirlenen doluluk eşiğinin (örneğin **Riskli ve Kritik**) üzerindeki konteynerler için gerçek sokak mesafelerine göre en kısa toplama rotasını oluşturmasını sağlar.

Mimari, fotoğraf işleme ve yapay zeka bağımlılığı olmadan tamamen **React Native (Expo)** mobil istemcisi, **Python (FastAPI)** sunucusu ve **ücretsiz / açık kaynak** teknolojiler üzerine kurulmuştur.

### Temel Özellikler
* **Hızlı 5 Seviyeli Durum Bildirimi:** Kullanıcı GPS ile en yakın konteyneri otomatik görür (veya yeni konteyner ekler) ve 5 seçenekten birini (**Boş, Az Dolu, Orta, Riskli, Kritik**) seçip kaydeder.
* **Tarihsel Raporlama ve Trend Analizi:** Mahalle, dönem (1, 3 veya 6 ay) ve haftanın günü (Pazartesi–Pazar) bazında ortalama doluluk seviyesi ve Riskli/Kritik görülme sıklıkları hesaplanır.
* **Dinamik ve Minimal Rota Optimizasyonu:** Seçilen mahallede anlık duruma veya 6 aylık gün bazlı ortalamaya göre eşik seviyenin üzerindeki konteynerler filtrelenir; gerçek sokak mesafelerine göre en kısa toplama rotası hesaplanıp haritada çizilir.

---

## 2. Ücretsiz ve Açık Kaynak Tech Stack Mimarisi

| Katman | Seçilen Teknoloji | Maliyet / Ücretsiz Limit | Neden Bu Teknoloji? |
| :--- | :--- | :--- | :--- |
| **Mobil Uygulama (Frontend)** | React Native + Expo (TypeScript, Expo Router) | %100 Ücretsiz (Açık Kaynak) | Tek kod tabanı ile iOS ve Android desteği; GPS ve hızlı durum seçimi arayüzleri için idealdir. |
| **Harita ve Görselleştirme** | `react-native-maps` (OpenStreetMap UrlTile) veya MapLibre GL Native | %100 Ücretsiz (API anahtarı / fatura zorunluluğu yok) | Google Maps API ücretlerinden kaçınarak ücretsiz harita, renkli pin ve rota poligonu çizimi sağlar. |
| **Grafikler (Raporlama)** | `react-native-gifted-charts` | %100 Ücretsiz (Açık Kaynak) | 1, 3 ve 6 aylık gün bazlı doluluk trendlerini performanslı sütun ve çizgi grafiklerle gösterir. |
| **Backend ve API** | Python 3.11+ ve FastAPI | %100 Ücretsiz (Açık Kaynak) | Veri analizi ve Google OR-Tools rota optimizasyonu Python ekosistemindedir; hızlı ve tip güvenli REST API sunar. |
| **Veritabanı** | Supabase (PostgreSQL + PostGIS) | Ücretsiz: 500 MB DB, sınırsız API isteği | Coğrafi koordinat sorguları (PostGIS) ve 6+ aylık zaman serisi raporlaması için sektör standardıdır. |
| **Kimlik Doğrulama (Auth)** | Supabase Auth (JWT) | Ücretsiz: Aylık 50.000 aktif kullanıcı | E-posta/şifre girişini yönetir; mobilin aldığı JWT token backend tarafından doğrulanır. |
| **Yol Mesafe Matrisi ve Rota Geometrisi** | OpenRouteService (ORS) API *(Alternatif: Self-Hosted OSRM)* | ORS: Günde 2.000 rota + 500 matris ücretsiz; OSRM: %100 Ücretsiz | Kuş uçuşu değil, gerçek tek yönlü sokak ve sürüş mesafelerini hesaplar ve GeoJSON rota çizgisi döner. |
| **Rota Optimizasyonu** | Google OR-Tools (Python) | %100 Ücretsiz (Apache 2.0 Açık Kaynak) | Eşik seviyenin üstündeki konteynerler için en kısa ve en hızlı turu (TSP / VRP) milisaniyeler içinde çözer. |
| **Backend Hosting** | Hugging Face Spaces (Docker) veya Oracle Cloud Always Free | Ücretsiz (HF Spaces: 2 vCPU, 16 GB RAM; Oracle: 4 OCPU, 24 GB RAM) | FastAPI ve OR-Tools servislerini uyku gecikmesi ve ek maliyet olmadan çalıştırır. |

---

## 3. Monorepo Yapısı, Yazılım Mimarisi ve Ekip İzolasyonu

### 3.1 Klasör Sınırları ve Git Çalışma Kuralları (Çakışmayı Önleme)
Proje tek bir GitHub reposu (`ECO_ROUTE/`) altında **kesin olarak ayrılmış iki klasör** halinde yürütülür:

```text
ECO_ROUTE/
├── backend/       # YALNIZCA 1. Kişi (Backend - Python / FastAPI) çalışır
├── mobile/        # YALNIZCA 2. Kişi (Mobil - React Native / Expo) çalışır
├── .gitignore     # Kök dizin ortak ayar (.env dosyaları asla push edilmez)
└── README.md      # Kök dizin ortak bilgi
```

* **Klasör Sınırı Kuralı:** Backend geliştiricisi `mobile/` klasörüne, Mobil geliştiricisi `backend/` klasörüne asla dokunmaz.
* **Git Branch Kuralı:** `main` dalına doğrudan commit atılmaz. 1. Kişi `feat/backend` dalında, 2. Kişi `feat/mobile` dalında çalışır; entegrasyon noktalarında `main` üzerinden temiz merge yapılır.
* **API Sözleşmesi Kuralı:** İki taraf arasındaki tek temas noktası Bölüm 5 ve Bölüm 7'de kilitlenen REST API JSON sözleşmesidir. Alan adları ve veri tipleri iki tarafın ortak onayı olmadan değiştirilmez.

### 3.2 Yazılım Mimarisi Yaklaşımları
1. **Sistem Geneli — Modüler Monolit:** Tüm backend tek bir FastAPI projesinde çalışır; kod tabanı 4 domain modülüne ayrılır: `containers/`, `measurements/`, `reports/`, `routing/`.
2. **Backend (FastAPI) — Pragmatik Katmanlı Mimari (Router / Service / Repository) + Adapter Deseni:**
   * **Router:** HTTP isteklerini karşılar, Pydantic ile doğrular ve JWT kontrolünden geçirir.
   * **Service:** Durum kaydı, eşik filtreleme, 6 aylık analiz ve rota optimizasyonu iş mantığını yürütür.
   * **Repository:** PostgreSQL ve PostGIS sorgularını izole eder.
   * **Adapter (`MatrixProvider`):** OpenRouteService çağrıları soyut arayüz arkasında tutulur; ileride self-hosted OSRM'ye geçiş tek sınıfla yapılır.
   * **Arka Plan İşleri:** Yeni durum bildirimi geldiğinde ilgili mahallenin eski `route_plans` önbelleğini temizleme işlemi FastAPI `BackgroundTasks` ile yürütülür.
3. **Mobil (React Native / Expo) — Özellik Bazlı (Feature-Based) Mimari:**
   * Modüller işlevine göre ayrılır: `features/auth`, `features/status-entry`, `features/map`, `features/reports`, `features/routes`.
   * **Server State (TanStack Query):** API'den gelen konteynerler, 6 aylık raporlar ve rotalar.
   * **Client / UI State (Zustand):** Seçili mahalle, minimum seviye eşiği (`minFillLevel`) ve haritada gösterilen aktif rota.

### 3.3 Uçtan Uca Veri Akışı ve Haberleşme Mimarisi
1. **Kimlik Doğrulama (`Supabase Auth -> JWT`):** Kullanıcı mobil uygulamadan Supabase Auth ile giriş yapar ve bir `access_token` (JWT) alır. Mobil uygulamadaki Axios interceptor, FastAPI'ye giden her isteğe `Authorization: Bearer <token>` başlığını otomatik ekler. FastAPI bu token'ı `SUPABASE_JWT_SECRET` ile doğrular.
2. **Durum Bildirimi (`Mobil -> FastAPI -> Supabase`):** Saha görevlisi GPS ile en yakın konteyneri seçer (veya yeni konteyner ekler) ve 1–5 arası doluluk seviyesini FastAPI'ye JSON olarak yollar. FastAPI kaydı `fill_logs` tablosuna yazar ve `BackgroundTasks` ile mahallenin eski `route_plans` önbelleğini temizler.
3. **Tarihsel Analiz ve Raporlama:** FastAPI, `fill_logs` verilerini 1, 3 veya 6 aylık pencerede haftanın günü (`day_of_week`) ve konteyner bazında gruplayarak ortalama doluluk seviyesini ve Riskli/Kritik sıklığını döner; mobil bunu grafiklerle çizer.
4. **Rota Optimizasyonu:** Mobil, seçili mahalle + eşik seviye + mod (`realtime` veya `historical_prediction`) + başlangıç GPS koordinatını FastAPI'ye gönderir. FastAPI eşik üstü konteynerleri çeker, OpenRouteService'ten gerçek sürüş matrisini alır, Google OR-Tools ile en kısa sırayı çözer, sokak GeoJSON poligonunu `route_plans` tablosunda önbellekler ve mobile döner.

### 3.4 Geliştirme ve Canlı Ortamda Mobil – Backend Haberleşmesi
* **Geliştirme Aşaması (Aynı Wi-Fi / Hotspot):** Backend geliştiricisi FastAPI'yi `uvicorn app.main:app --host 0.0.0.0 --port 8000` ile tüm yerel ağa açar; mobil geliştirici `mobile/.env` içindeki `EXPO_PUBLIC_API_URL` değerine bu yerel IP'yi (`http://192.168.x.x:8000`) yazar.
* **Farklı İnternet Ağlarında Geliştirme:** İki kişi farklı ağlardaysa backend geliştiricisi yerel portu `ngrok http 8000` (veya Cloudflare Tunnel) ile geçici HTTPS adresine açar ve bu adresi mobil geliştiriciyle paylaşır.
* **Canlı Yayın (Production):** Backend Docker ile **Hugging Face Spaces** veya **Oracle Cloud Always Free** üzerine deploy edildiğinde mobil geliştirici yalnızca `EXPO_PUBLIC_API_URL` satırını canlı HTTPS URL ile değiştirir; kodda başka değişiklik gerekmez.

---

## 4. Veritabanı Şeması (PostgreSQL + PostGIS + RLS)
Supabase üzerinde `CREATE EXTENSION IF NOT EXISTS postgis;` etkinleştirildikten sonra 4 temel tablo ve RLS politikaları kurulur:

### 4.1 Tablolar
* **`neighborhoods` (Mahalleler):** `id` (UUID PK), `name` (TEXT), `district` (TEXT), `boundary` (`GEOGRAPHY(POLYGON, 4326)`, opsiyonel).
* **`containers` (Çöp Konteynerleri):** `id` (UUID PK), `neighborhood_id` (`UUID FK -> neighborhoods.id`), `code` (TEXT UNIQUE, örn. `"KDK-001"`), `location` (`GEOGRAPHY(POINT, 4326)`, GIST indeksli), `capacity_liters` (INTEGER, varsayılan 800), `created_at` (TIMESTAMPTZ).
* **`fill_logs` (Doluluk Durum Kayıtları):** `id` (UUID PK), `container_id` (`UUID FK -> containers.id`), `user_id` (UUID), `fill_level` (SMALLINT, `CHECK 1..5`), `status_label` (TEXT, `CHECK empty|low|medium|risky|critical`), `note` (TEXT, opsiyonel), `measured_at` (TIMESTAMPTZ), `day_of_week` (SMALLINT, `CHECK 0..6`). İndeksler: `(container_id, measured_at DESC)` ve `(day_of_week, measured_at DESC)`.
* **`route_plans` (Oluşturulan Rotalar / Önbellek):** `id` (UUID PK), `neighborhood_id` (`UUID FK -> neighborhoods.id`), `min_fill_level` (SMALLINT, `CHECK 1..5`), `mode` (TEXT, `realtime | historical_prediction`), `day_of_week` (SMALLINT, `CHECK 0..6`, opsiyonel), `ordered_container_ids` (JSONB), `total_distance_meters` (INTEGER), `estimated_duration_seconds` (INTEGER), `route_geometry` (JSONB), `created_at` (TIMESTAMPTZ).
* **Güvenlik (RLS):** Tüm tablolarda Row Level Security aktiftir; yalnızca kimliği doğrulanmış (`authenticated`) kullanıcılar işlem yapabilir.

### 4.2 6 Aylık Gün Bazlı Analiz Sorgu Mantığı
Belirli bir mahallede son 6 ay boyunca seçili günde (örneğin Pazartesi: `day_of_week = 1`) ortalama doluluk seviyesi **Riskli ve üzeri ($\ge 4.0$)** olan konteynerleri çekmek için `fill_logs` ve `containers` birleştirilir, `measured_at >= NOW() - INTERVAL '6 months'` filtresi uygulanır, `GROUP BY container_id` ile `AVG(fill_level)` ve `COUNT(*) FILTER (WHERE fill_level >= 4)` hesaplanır ve `HAVING AVG(fill_level) >= 4.0` koşuluyla yalnızca kritik konteynerler rota motoruna iletilir.

---

## 5. Doluluk Seviyesi Sınıflandırma ve Skorlama Sözleşmesi

| Seviye (`fill_level`) | Etiket (`status_label`) | Türkçe Görünüm | Harita / Buton Rengi | Saha Tanımı | Varsayılan Rota Davranışı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | `empty` | **Boş** | Koyu Yeşil (`#15803D`) | Konteyner boş veya yeni boşaltılmış | Rotaya dahil edilmez |
| **2** | `low` | **Az Dolu** | Açık Yeşil (`#65A30D`) | Düşük doluluk (~%25 civarı), aciliyet yok | Rotaya dahil edilmez |
| **3** | `medium` | **Orta** | Sarı (`#EAB308`) | Yarı dolu (~%50 civarı), normal seyrinde | Eşik 3 seçilirse dahil edilir |
| **4** | `risky` | **Riskli** | Turuncu (`#F97316`) | Dolmaya çok yakın (~%75–90), toplanmalı | Varsayılan rota eşiği (4 ve üzeri) |
| **5** | `critical` | **Kritik** | Kırmızı (`#DC2626`) | Tamamen dolu veya taşmış, acil müdahale | En yüksek öncelikli rota durağı |

* **Haftanın Günleri (`day_of_week`):** `0` = Pazar, `1` = Pazartesi, `2` = Salı, `3` = Çarşamba, `4` = Perşembe, `5` = Cuma, `6` = Cumartesi.

---

## 6. Rota Optimizasyonu Mimarisi (OpenRouteService + Google OR-Tools)
1. **Önbellek Kontrolü:** Aynı mahalle, `min_fill_level`, `mode` ve `day_of_week` için `route_plans` tablosunda güncel kayıt varsa harici API'ye gitmeden direkt önbellekten dönülür.
2. **Kenar Durum (Edge-Case) Yönetimi:** Eşik üstünde 0 konteyner varsa boş rota mesajı dönülür; 1 konteyner varsa OR-Tools çalıştırılmadan doğrudan başlangıç noktasından o konteynere Directions rotası çekilir.
3. **Mesafe ve Süre Matrisi:** Başlangıç noktası + eşik üstü $N$ konteyner koordinatı OpenRouteService `POST /v2/matrix/driving-car` endpoint'ine `[lng, lat]` sırasıyla gönderilerek $N \times N$ gerçek sürüş matrisi alınır.
4. **En Kısa Rota Hesabı (OR-Tools):** `RoutingIndexManager` ve `RoutingModel` ile toplam mesafe/süre minimize edilir; `fill_level == 5` (Kritik) duraklara öncelik uygulanır.
5. **Gerçek Sokak Geometrisi:** Optimal sıraya göre OpenRouteService Directions API'den GeoJSON `LineString` çizgisi (`[lng, lat]` formatında) alınır, `route_plans` tablosuna kaydedilir ve mobile iletilir. Mobil taraf çizim sırasında `[lng, lat]` çiftlerini `{ latitude, longitude }` biçimine dönüştürür.

---

## 7. Kilitli REST API Sözleşmesi (FastAPI)
Tüm uç noktalar `Authorization: Bearer <supabase_access_token>` başlığı ile korunur:

| Metod | Endpoint | Görev ve Parametreler |
| :--- | :--- | :--- |
| `GET` | `/api/v1/containers` | `neighborhood_id` veya harita sınırları (`min_lat`, `min_lng`, `max_lat`, `max_lng`) ile konteyner listesini ve son doluluk durumunu döner. |
| `POST` | `/api/v1/containers` | Yeni konteyneri (`neighborhood_id`, `code`, `lat`, `lng`, `capacity_liters`) PostGIS `POINT` olarak kaydeder. |
| `POST` | `/api/v1/measurements` | `{ container_id, fill_level, status_label, note }` alır; `day_of_week` hesaplayıp `fill_logs`'a yazar ve `BackgroundTasks` ile ilgili mahallenin rota önbelleğini temizler. |
| `GET` | `/api/v1/reports/neighborhood/{neighborhood_id}` | `?months=1\|3\|6` ve opsiyonel `day_of_week` ile gün bazlı ortalama doluluk seviyesi (`daily_trends`) ve en kritik konteyner listesini (`top_critical_containers`) döner. |
| `POST` | `/api/v1/routes/optimize` | `{ neighborhood_id, min_fill_level, mode, day_of_week, start_location }` alır; sıralı durakları (`ordered_stops`), toplam mesafeyi (m), süreyi (sn) ve GeoJSON `route_geometry` çizgisini döner. |

---

## 8. React Native (Expo) Uygulama Mimarisi (`mobile/`)

### Önerilen Ücretsiz Paketler
* **Çatı ve Yönlendirme:** `expo` (TypeScript), `expo-router`
* **Konum ve Harita:** `expo-location`, `react-native-maps` (OpenStreetMap UrlTile) veya `@maplibre/maplibre-react-native`
* **Grafik ve Arayüz:** `react-native-gifted-charts`, `react-native-svg`, `react-native-paper` (veya `nativewind`)
* **Auth, Veri ve Durum:** `@supabase/supabase-js`, `@react-native-async-storage/async-storage`, `@tanstack/react-query`, `zustand`, `axios`

### Klasör Yapısı
* `app/_layout.tsx` — TanStack Query sağlayıcısı ve Supabase oturum kontrolü
* `app/(auth)/login.tsx` — Giriş Yap / Kayıt Ol ekranı
* `app/(tabs)/map.tsx` — 5 renk kodlu konteyner haritası, pin detay alt kartı ve rota poligonu çizimi
* `app/(tabs)/report-status.tsx` — GPS ile en yakın konteyner seçimi, yeni konteyner ekleme modalı ve 5 büyük butonlu durum bildirimi
* `app/(tabs)/reports.tsx` — 1 / 3 / 6 aylık dönem seçicili gün bazlı doluluk grafikleri ve en kritik konteyner listesi
* `app/(tabs)/routes.tsx` — Eşik seçimi (**Orta+**, **Riskli ve Kritik**, **Sadece Kritik**), mod seçimi (**Anlık** / **6 Aylık Geçmiş**) ve rota özeti
* `src/features/` — `auth/`, `status-entry/`, `map/`, `reports/`, `routes/`
* `src/shared/` — `api.ts`, `supabase.ts`, `statusLevels.ts`, `types.ts`
* `src/store/` — `useAppStore.ts` (Zustand)

---

## 9. Ücretsiz Hosting ve Maliyet Kontrol İpuçları
1. **Sıfır Medya ve AI Yükü:** Fotoğraf ve AI çağrısı olmadığı için trafik yalnızca küçük JSON paketlerinden oluşur; ekstra depolama veya AI API kotası gerekmez.
2. **Kesintisiz Ücretsiz Backend:** Render Free uyku gecikmesi yerine **Hugging Face Spaces (Docker SDK)** veya **Oracle Cloud Always Free** tercih edilir.
3. **Veritabanı Verimliliği:** Supabase Free Tier'ın 500 MB limiti yalnızca hafif sayısal/metin durum kayıtlarıyla milyonlarca satırı ücretsiz barındırır.
4. **Rota Önbellekleme:** Yeni bir durum bildirimi gelmedikçe aynı parametreler için `route_plans` tablosundan servis verilerek OpenRouteService günlük 500 matris limiti korunur.
5. **Ücretsiz Mobil Derleme:** Geliştirme sürecinde **Expo Go**, Android APK dağıtımında ücretsiz yerel Gradle derlemesi (`npx expo prebuild`) veya EAS Build ücretsiz kotası kullanılır.

---

## 10. 2 Kişilik 10 Saatlik Paralel Uygulama Planı (Özet)
Detaylı komutlar, SQL şeması ve kod şablonları ilgili kişilerin kendi iş planı dokümanlarında yer alır; iki geliştiricinin senkronizasyon haritası aşağıdaki gibidir:

| Saat Aralığı | 1. Kişi — Backend (`backend/`) | 2. Kişi — Mobil (`mobile/`) |
| :--- | :--- | :--- |
| **0.00 – 1.00** | Supabase (PostGIS, 4 tablo, indeksler, RLS) ve OpenRouteService kurulumu; `SUPABASE_URL`, `ANON_KEY` ve JSON sözleşmesini paylaşma | Expo projesi, paket kurulumları, `mobile/` klasör yapısı, `statusLevels.ts`, `api.ts`, `types.ts` ve Expo Go cihaz testi |
| **1.00 – 3.00** | FastAPI iskeleti, JWT auth middleware, `GET/POST /containers` ve `POST /measurements` uç noktaları + Swagger testi | Supabase giriş ekranı (`login.tsx`), GPS ile yakın konteyner bulma, yeni konteyner modalı ve 5 butonlu durum bildirimi (`report-status.tsx`) |
| **3.00 – 5.00** | `GET /reports/neighborhood/{id}` (1/3/6 aylık gün bazlı ortalama ve kritik konteyner SQL sorguları) | OpenStreetMap harita ekranı (`map.tsx`), 5 renkli pinler, detay kartı ve ilk 3 canlı backend endpoint'ine bağlanma |
| **5.00 – 7.50** | OpenRouteService `MatrixProvider` + Google OR-Tools + GeoJSON önbellekli `POST /routes/optimize` motoru | 6 aylık grafik ekranı (`reports.tsx`) ve eşik/mod seçicili rota ekranı (`routes.tsx`) |
| **7.50 – 9.00** | `Dockerfile` hazırlığı ve Hugging Face Spaces / Oracle Cloud canlı deploy; canlı HTTPS URL paylaşımı | Haritada `<Polyline>` sokak rotası ve 1, 2, 3... durak numaralarının çizimi; canlı sunucu URL'sine geçiş |
| **9.00 – 10.00** | Ortak uçtan uca test: Giriş -> Yeni konteyner -> Kritik bildirim -> 6 aylık rapor -> Rota çizimi + `main` merge | Ortak uçtan uca cihaz testi, loading/boş/hata durumları kontrolü + `main` merge |