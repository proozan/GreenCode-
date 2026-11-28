-- ============================================================================
-- ECO_ROUTE — PostgreSQL + PostGIS Veritabanı Şeması ve RLS Kurulumu
-- Kaynak: plan.md Bölüm 4 & Supabase Postgres Best Practices
-- Supabase SQL Editor veya backend/scripts/init_db.py ile çalıştırılabilir.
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

CREATE INDEX IF NOT EXISTS idx_fill_logs_user_id
    ON public.fill_logs (user_id);

-- Önceden oluşturulmuş tabloda user_id NOT NULL ise seed ve anonim demo kayıtları için nullable yap
ALTER TABLE public.fill_logs ALTER COLUMN user_id DROP NOT NULL;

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

-- 5. Rol Yetkileri (Data API Güvenliği: anon yazma yetkisi kaldırılır, authenticated yetkilendirilir)
GRANT USAGE ON SCHEMA public TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.neighborhoods, public.containers, public.fill_logs, public.route_plans TO authenticated;
REVOKE INSERT, UPDATE, DELETE ON public.neighborhoods, public.containers, public.fill_logs, public.route_plans FROM anon;

-- 6. Row Level Security (RLS) — (select auth.uid()) önbellekli performans ve sahiplik politikaları
ALTER TABLE public.neighborhoods ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.containers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.fill_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.route_plans ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS authenticated_all_neighborhoods ON public.neighborhoods;
DROP POLICY IF EXISTS authenticated_select_neighborhoods ON public.neighborhoods;
CREATE POLICY authenticated_select_neighborhoods ON public.neighborhoods
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) IS NOT NULL);

DROP POLICY IF EXISTS authenticated_all_containers ON public.containers;
DROP POLICY IF EXISTS authenticated_select_containers ON public.containers;
DROP POLICY IF EXISTS authenticated_insert_containers ON public.containers;
CREATE POLICY authenticated_select_containers ON public.containers
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) IS NOT NULL);

DROP POLICY IF EXISTS authenticated_all_fill_logs ON public.fill_logs;
DROP POLICY IF EXISTS authenticated_select_fill_logs ON public.fill_logs;
DROP POLICY IF EXISTS authenticated_insert_own_fill_logs ON public.fill_logs;
DROP POLICY IF EXISTS authenticated_update_own_fill_logs ON public.fill_logs;
DROP POLICY IF EXISTS authenticated_delete_own_fill_logs ON public.fill_logs;
CREATE POLICY authenticated_select_fill_logs ON public.fill_logs
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) IS NOT NULL);
CREATE POLICY authenticated_insert_own_fill_logs ON public.fill_logs
    FOR INSERT TO authenticated
    WITH CHECK (
        (SELECT auth.uid()) IS NOT NULL
        AND (user_id IS NULL OR user_id = (SELECT auth.uid()))
    );
CREATE POLICY authenticated_update_own_fill_logs ON public.fill_logs
    FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = user_id)
    WITH CHECK ((SELECT auth.uid()) = user_id);
CREATE POLICY authenticated_delete_own_fill_logs ON public.fill_logs
    FOR DELETE TO authenticated
    USING ((SELECT auth.uid()) = user_id);

DROP POLICY IF EXISTS authenticated_all_route_plans ON public.route_plans;
DROP POLICY IF EXISTS authenticated_select_route_plans ON public.route_plans;
DROP POLICY IF EXISTS authenticated_insert_route_plans ON public.route_plans;
DROP POLICY IF EXISTS authenticated_delete_route_plans ON public.route_plans;
CREATE POLICY authenticated_select_route_plans ON public.route_plans
    FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) IS NOT NULL);
CREATE POLICY authenticated_insert_route_plans ON public.route_plans
    FOR INSERT TO authenticated
    WITH CHECK ((SELECT auth.uid()) IS NOT NULL);
CREATE POLICY authenticated_delete_route_plans ON public.route_plans
    FOR DELETE TO authenticated
    USING ((SELECT auth.uid()) IS NOT NULL);
