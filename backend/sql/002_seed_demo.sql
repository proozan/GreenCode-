-- ============================================================================
-- ECO_ROUTE — İstanbul Aydın Üniversitesi (T Blok / Beşyol, Küçükçekmece)
-- Hazır 10 Konteyner + Zengin 6 Aylık (7 Günlük) Kampüs Doluluk Geçmişi
-- Merkez: T Blok (1. Akasya Sok., Beşyol Mah.) ≈ 40.99175, 28.79750
-- ============================================================================

-- 1. Mahalle kaydı (11111111-1111-1111-1111-111111111111 sabit ID)
INSERT INTO public.neighborhoods (id, name, district)
VALUES ('11111111-1111-1111-1111-111111111111', 'Beşyol (İAÜ T Blok)', 'Küçükçekmece')
ON CONFLICT (id) DO UPDATE
SET name = EXCLUDED.name, district = EXCLUDED.district;

-- Eski örnek Kadıköy konteynerlerini temizle
DELETE FROM public.containers WHERE code LIKE 'KDK-%';

-- 2. İAÜ T Blok ve yakın çevresi 10 hazır konteyner (OSRM ile %100 gerçek yol kenarına oturtulmuş koordinatlar, ST_MakePoint(lng, lat))
INSERT INTO public.containers (id, neighborhood_id, code, location, capacity_liters)
VALUES
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001', '11111111-1111-1111-1111-111111111111', 'IAU-T01', ST_SetSRID(ST_MakePoint(28.798059, 40.991819), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa002', '11111111-1111-1111-1111-111111111111', 'IAU-T02', ST_SetSRID(ST_MakePoint(28.801202, 40.993323), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa003', '11111111-1111-1111-1111-111111111111', 'IAU-T03', ST_SetSRID(ST_MakePoint(28.793097, 40.994186), 4326)::geography, 1100),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa004', '11111111-1111-1111-1111-111111111111', 'IAU-T04', ST_SetSRID(ST_MakePoint(28.803651, 40.989401), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa005', '11111111-1111-1111-1111-111111111111', 'IAU-T05', ST_SetSRID(ST_MakePoint(28.790121, 40.989538), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa006', '11111111-1111-1111-1111-111111111111', 'IAU-T06', ST_SetSRID(ST_MakePoint(28.807033, 40.996453), 4326)::geography, 1100),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa007', '11111111-1111-1111-1111-111111111111', 'IAU-T07', ST_SetSRID(ST_MakePoint(28.788194, 40.996099), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa008', '11111111-1111-1111-1111-111111111111', 'IAU-T08', ST_SetSRID(ST_MakePoint(28.798455, 40.986629), 4326)::geography, 800),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa009', '11111111-1111-1111-1111-111111111111', 'IAU-T09', ST_SetSRID(ST_MakePoint(28.803638, 40.991918), 4326)::geography, 1100),
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa010', '11111111-1111-1111-1111-111111111111', 'IAU-T10', ST_SetSRID(ST_MakePoint(28.796680, 40.997806), 4326)::geography, 800)
ON CONFLICT (code) DO UPDATE
SET
    neighborhood_id = EXCLUDED.neighborhood_id,
    location = EXCLUDED.location,
    capacity_liters = EXCLUDED.capacity_liters;

-- 3. 6 Aylık (7 günün tamamını kapsayan ~140 kayıtlık) kampüs yoğunluk geçmişi (Idempotent)
WITH history_base AS (
    SELECT
        c.id AS container_id,
        c.code,
        (NOW() - (d.days_ago || ' days')::interval) AS ts,
        EXTRACT(DOW FROM (NOW() AT TIME ZONE 'Europe/Istanbul' - (d.days_ago || ' days')::interval))::smallint AS dow,
        d.days_ago
    FROM public.containers c
    CROSS JOIN generate_series(2, 165, 11) AS d(days_ago)
    WHERE c.neighborhood_id = '11111111-1111-1111-1111-111111111111'
),
scored AS (
    SELECT
        container_id,
        ts,
        dow,
        -- Hafta içi (1..5) yoğun kampüs, hafta sonu (0, 6) daha sakin; T01/T04/T06/T02 kritik eğilimli
        LEAST(5, GREATEST(1,
            CASE
                WHEN code IN ('IAU-T01', 'IAU-T04') THEN CASE WHEN dow BETWEEN 1 AND 5 THEN 5 ELSE 3 END
                WHEN code IN ('IAU-T02', 'IAU-T06', 'IAU-T09') THEN CASE WHEN dow BETWEEN 1 AND 5 THEN 4 ELSE 2 END
                WHEN code IN ('IAU-T03', 'IAU-T08') THEN CASE WHEN dow IN (1, 3, 5) THEN 4 ELSE 3 END
                ELSE CASE WHEN dow BETWEEN 1 AND 5 THEN 2 ELSE 1 END
            END
            + CASE WHEN (days_ago % 3 = 0) AND dow IN (1, 4, 5) THEN 1 ELSE 0 END
            - CASE WHEN (days_ago % 5 = 0) AND dow IN (0, 2) THEN 1 ELSE 0 END
        ))::smallint AS lvl
    FROM history_base
)
INSERT INTO public.fill_logs (container_id, fill_level, status_label, note, measured_at, day_of_week)
SELECT
    s.container_id,
    s.lvl,
    CASE s.lvl
        WHEN 1 THEN 'empty'
        WHEN 2 THEN 'low'
        WHEN 3 THEN 'medium'
        WHEN 4 THEN 'risky'
        ELSE 'critical'
    END,
    'İAÜ 6 aylık örnek geçmiş',
    s.ts,
    s.dow
FROM scored s
WHERE NOT EXISTS (
    SELECT 1 FROM public.fill_logs fl WHERE fl.note = 'İAÜ 6 aylık örnek geçmiş'
);

-- 4. Güncel başlangıç durumları (haritada 5 rengin tamamı görünsün; zaten güncel kayıt varsa tekrar ekleme)
INSERT INTO public.fill_logs (container_id, fill_level, status_label, note, measured_at, day_of_week)
SELECT
    v.container_id,
    v.fill_level,
    v.status_label,
    v.note,
    NOW(),
    EXTRACT(DOW FROM (NOW() AT TIME ZONE 'Europe/Istanbul'))::smallint
FROM (
    VALUES
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa001'::uuid, 5::smallint, 'critical', 'T Blok önü - Kritik dolu'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa002'::uuid, 4::smallint, 'risky',    '1. Akasya Sok. doğu - Riskli'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa003'::uuid, 3::smallint, 'medium',   'İnönü Cad. girişi - Orta'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa004'::uuid, 5::smallint, 'critical', 'Kampüs otopark yanı - Kritik'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa005'::uuid, 2::smallint, 'low',      'Beşyol ara sokak - Az dolu'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa006'::uuid, 4::smallint, 'risky',    'Kafeterya çıkışı - Riskli'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa007'::uuid, 1::smallint, 'empty',    'Yeni boşaltıldı - Boş'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa008'::uuid, 3::smallint, 'medium',   'E-5 yan yol yakını - Orta'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa009'::uuid, 4::smallint, 'risky',    'Spor alanı çevresi - Riskli'),
        ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaa010'::uuid, 2::smallint, 'low',      'Kuzey çıkış - Az dolu')
) AS v(container_id, fill_level, status_label, note)
WHERE NOT EXISTS (
    SELECT 1 FROM public.fill_logs fl
    WHERE fl.container_id = v.container_id AND fl.measured_at >= NOW() - INTERVAL '1 day'
);

-- Eski rota önbelleğini temizle
DELETE FROM public.route_plans WHERE neighborhood_id = '11111111-1111-1111-1111-111111111111';
