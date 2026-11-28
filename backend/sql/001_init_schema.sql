-- ============================================================================
-- ECO_ROUTE — PostgreSQL + PostGIS Veritabanı Şeması ve RLS Kurulumu
-- Kaynak: plan.md Bölüm 4 & Bölüm 5 (Tek Doğruluk Kaynağı)
-- Supabase SQL Editor üzerinde doğrudan çalıştırılabilir (idempotent).
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS postgis;

-- 1. Mahalleler (neighborhoods)
CREATE TABLE IF NOT EXISTS public.neighborhoods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    district TEXT NOT NULL,
    boundary GEOGRAPHY(POLYGON, 4326),
    CONSTRAINT uq_neighborhoods_district_name UNIQUE (district, name)
);

-- 2. Çöp Konteynerleri (containers)
CREATE TABLE IF NOT EXISTS public.containers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    neighborhood_id UUID NOT NULL REFERENCES public.neighborhoods(id) ON DELETE CASCADE,
    code TEXT NOT NULL UNIQUE,
    location GEOGRAPHY(POINT, 4326) NOT NULL,
    capacity_liters INTEGER NOT NULL DEFAULT 800 CHECK (capacity_liters > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_containers_location_gist
    ON public.containers USING GIST (location);

CREATE INDEX IF NOT EXISTS idx_containers_neighborhood_id
    ON public.containers (neighborhood_id);

-- 3. Doluluk Durum Kayıtları (fill_logs)
-- Haftanın günleri: 0=Pazar, 1=Pazartesi, 2=Salı, 3=Çarşamba, 4=Perşembe, 5=Cuma, 6=Cumartesi
CREATE TABLE IF NOT EXISTS public.fill_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    container_id UUID NOT NULL REFERENCES public.containers(id) ON DELETE CASCADE,
    user_id UUID,
    fill_level SMALLINT NOT NULL CHECK (fill_level BETWEEN 1 AND 5),
    status_label TEXT NOT NULL CHECK (status_label IN ('empty', 'low', 'medium', 'risky', 'critical')),
    note TEXT,
    measured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    day_of_week SMALLINT NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    CONSTRAINT chk_fill_level_label_match CHECK (
        (fill_level = 1 AND status_label = 'empty') OR
        (fill_level = 2 AND status_label = 'low') OR
        (fill_level = 3 AND status_label = 'medium') OR
        (fill_level = 4 AND status_label = 'risky') OR
        (fill_level = 5 AND status_label = 'critical')
    )
);

CREATE INDEX IF NOT EXISTS idx_fill_logs_container_measured
    ON public.fill_logs (container_id, measured_at DESC);

CREATE INDEX IF NOT EXISTS idx_fill_logs_dow_measured
    ON public.fill_logs (day_of_week, measured_at DESC);

-- 4. Oluşturulan Rotalar / Önbellek (route_plans)
CREATE TABLE IF NOT EXISTS public.route_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    neighborhood_id UUID NOT NULL REFERENCES public.neighborhoods(id) ON DELETE CASCADE,
    min_fill_level SMALLINT NOT NULL CHECK (min_fill_level BETWEEN 1 AND 5),
    mode TEXT NOT NULL CHECK (mode IN ('realtime', 'historical_prediction')),
    day_of_week SMALLINT CHECK (day_of_week BETWEEN 0 AND 6),
    ordered_container_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    total_distance_meters INTEGER NOT NULL DEFAULT 0,
    estimated_duration_seconds INTEGER NOT NULL DEFAULT 0,
    route_geometry JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_route_plans_lookup
    ON public.route_plans (neighborhood_id, min_fill_level, mode, day_of_week, created_at DESC);

-- 5. Row Level Security (RLS) — Yalnızca authenticated kullanıcılar
ALTER TABLE public.neighborhoods ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.containers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.fill_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.route_plans ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE schemaname = 'public' AND tablename = 'neighborhoods' AND policyname = 'authenticated_all_neighborhoods'
    ) THEN
        CREATE POLICY authenticated_all_neighborhoods ON public.neighborhoods
            FOR ALL TO authenticated USING (true) WITH CHECK (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE schemaname = 'public' AND tablename = 'containers' AND policyname = 'authenticated_all_containers'
    ) THEN
        CREATE POLICY authenticated_all_containers ON public.containers
            FOR ALL TO authenticated USING (true) WITH CHECK (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE schemaname = 'public' AND tablename = 'fill_logs' AND policyname = 'authenticated_all_fill_logs'
    ) THEN
        CREATE POLICY authenticated_all_fill_logs ON public.fill_logs
            FOR ALL TO authenticated USING (true) WITH CHECK (true);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_policies WHERE schemaname = 'public' AND tablename = 'route_plans' AND policyname = 'authenticated_all_route_plans'
    ) THEN
        CREATE POLICY authenticated_all_route_plans ON public.route_plans
            FOR ALL TO authenticated USING (true) WITH CHECK (true);
    END IF;
END $$;
