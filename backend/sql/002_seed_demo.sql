-- ============================================================================
-- ECO_ROUTE — Geliştirme / Demo Başlangıç Verisi (Opsiyonel Seed)
-- Kadıköy / Caferağa & Moda örnek mahalle ve konteyner kayıtları
-- ============================================================================

INSERT INTO public.neighborhoods (id, name, district)
VALUES
    ('11111111-1111-1111-1111-111111111111', 'Caferağa', 'Kadıköy'),
    ('22222222-2222-2222-2222-222222222222', 'Osmanağa', 'Kadıköy')
ON CONFLICT (district, name) DO NOTHING;

INSERT INTO public.containers (neighborhood_id, code, location, capacity_liters)
VALUES
    ('11111111-1111-1111-1111-111111111111', 'KDK-001', ST_SetSRID(ST_MakePoint(29.0255, 40.9862), 4326)::geography, 800),
    ('11111111-1111-1111-1111-111111111111', 'KDK-002', ST_SetSRID(ST_MakePoint(29.0281, 40.9845), 4326)::geography, 800),
    ('11111111-1111-1111-1111-111111111111', 'KDK-003', ST_SetSRID(ST_MakePoint(29.0304, 40.9819), 4326)::geography, 1100),
    ('11111111-1111-1111-1111-111111111111', 'KDK-004', ST_SetSRID(ST_MakePoint(29.0238, 40.9831), 4326)::geography, 800)
ON CONFLICT (code) DO NOTHING;
