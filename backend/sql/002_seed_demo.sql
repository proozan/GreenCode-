-- ============================================================================
-- ECO_ROUTE — İstanbul Aydın Üniversitesi (T Blok / Beşyol, Küçükçekmece)
-- Hazır 10 Konteyner + Başlangıç ve Tarihsel Doluluk Verisi (Idempotent)
-- Merkez: T Blok (1. Akasya Sok., Beşyol Mah.) ≈ 40.99175, 28.79750
-- ============================================================================

-- 1. Mahalle kaydı (11111111-1111-1111-1111-111111111111 sabit ID)
INSERT INTO public.neighborhoods (id, name, district)
VALUES ('11111111-1111-1111-1111-111111111111', 'Beşyol (İAÜ T Blok)', 'Küçükçekmece')
ON CONFLICT (id) DO UPDATE
SET name = EXCLUDED.name, district = EXCLUDED.district;

-- Eski örnek Kadıköy konteynerlerini temizle
DELETE FROM public.containers WHERE code LIKE 'KDK-%';

-- 2. İAÜ T Blok ve yakın çevresi 10 hazır konteyner (ST_MakePoint(lng, lat))
INSERT INTO public.containers (id, neighborhood_id, code, location, capacity_liters)
VALUES
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001', '11111111-1111-1111-1111-111111111111', 'IAU-T01', ST_SetSRID(ST_MakePoint(28.79750, 40.99175), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa002', '11111111-1111-1111-1111-111111111111', 'IAU-T02', ST_SetSRID(ST_MakePoint(28.79825, 40.99210), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa003', '11111111-1111-1111-1111-111111111111', 'IAU-T03', ST_SetSRID(ST_MakePoint(28.79680, 40.99235), 4326)::geography, 1100),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa004', '11111111-1111-1111-1111-111111111111', 'IAU-T04', ST_SetSRID(ST_MakePoint(28.79880, 40.99120), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa005', '11111111-1111-1111-1111-111111111111', 'IAU-T05', ST_SetSRID(ST_MakePoint(28.79620, 40.99110), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa006', '11111111-1111-1111-1111-111111111111', 'IAU-T06', ST_SetSRID(ST_MakePoint(28.79950, 40.99260), 4326)::geography, 1100),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa007', '11111111-1111-1111-1111-111111111111', 'IAU-T07', ST_SetSRID(ST_MakePoint(28.79550, 40.99270), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa008', '11111111-1111-1111-1111-111111111111', 'IAU-T08', ST_SetSRID(ST_MakePoint(28.79790, 40.99050), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa009', '11111111-1111-1111-1111-111111111111', 'IAU-T09', ST_SetSRID(ST_MakePoint(28.80010, 40.99165), 4326)::geography, 1100),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa010', '11111111-1111-1111-1111-111111111111', 'IAU-T10', ST_SetSRID(ST_MakePoint(28.79695, 40.99320), 4326)::geography, 800)
ON CONFLICT (code) DO UPDATE
SET
    neighborhood_id = EXCLUDED.neighborhood_id,
    location = EXCLUDED.location,
    capacity_liters = EXCLUDED.capacity_liters;

-- 3. Başlangıç doluluk kayıtları (yalnızca bu konteynerlerde hiç kayıt yoksa ekle)
INSERT INTO public.fill_logs (container_id, fill_level, status_label, note, measured_at, day_of_week)
SELECT
    v.container_id,
    v.fill_level,
    v.status_label,
    v.note,
    NOW() - (v.days_ago || ' days')::interval,
    EXTRACT(DOW FROM (NOW() AT TIME ZONE 'Europe/Istanbul' - (v.days_ago || ' days')::interval))::smallint
FROM (
    VALUES
        -- Güncel durumlar (haritada 5 rengin tamamı görünsün)
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001'::uuid, 5::smallint, 'critical', 'T Blok önü - Kritik dolu', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa002'::uuid, 4::smallint, 'risky',    '1. Akasya Sok. doğu - Riskli', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa003'::uuid, 3::smallint, 'medium',   'İnönü Cad. girişi - Orta', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa004'::uuid, 5::smallint, 'critical', 'Kampüs otopark yanı - Kritik', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa005'::uuid, 2::smallint, 'low',      'Beşyol ara sokak - Az dolu', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa006'::uuid, 4::smallint, 'risky',    'Kafeterya çıkışı - Riskli', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa007'::uuid, 1::smallint, 'empty',    'Yeni boşaltıldı - Boş', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa008'::uuid, 3::smallint, 'medium',   'E-5 yan yol yakını - Orta', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa009'::uuid, 4::smallint, 'risky',    'Spor alanı çevresi - Riskli', 0),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa010'::uuid, 2::smallint, 'low',      'Kuzey çıkış - Az dolu', 0),
        -- 1-3-6 aylık rapor grafikleri için geçmiş kayıtlar
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001'::uuid, 5::smallint, 'critical', 'Haftalık yoğunluk', 7),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001'::uuid, 4::smallint, 'risky',    'Haftalık yoğunluk', 14),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001'::uuid, 5::smallint, 'critical', 'Aylık yoğunluk', 35),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa002'::uuid, 4::smallint, 'risky',    'Haftalık yoğunluk', 5),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa002'::uuid, 4::smallint, 'risky',    'Aylık yoğunluk', 40),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa004'::uuid, 5::smallint, 'critical', 'Haftalık yoğunluk', 3),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa004'::uuid, 5::smallint, 'critical', 'Aylık yoğunluk', 65),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa006'::uuid, 4::smallint, 'risky',    'Haftalık yoğunluk', 10),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa009'::uuid, 4::smallint, 'risky',    'Aylık yoğunluk', 110)
) AS v(container_id, fill_level, status_label, note, days_ago)
WHERE NOT EXISTS (
    SELECT 1 FROM public.fill_logs fl WHERE fl.container_id = v.container_id
);

-- Eski rota önbelleğini temizle
DELETE FROM public.route_plans WHERE neighborhood_id = '11111111-1111-1111-1111-111111111111';
