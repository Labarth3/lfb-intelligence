-- ============================================================================
-- LFB warehouse: star schema built from the silver Parquet files.
--
--                 dim_date        dim_borough     dim_incident_type
--                     \               |               /
--                      \              |              /
--   dim_weather_hour --- fact_incident (1 row per incident)
--                             |
--                             | incident_number
--                             |
--   dim_station ------- fact_mobilisation (1 row per fire engine sent) --- dim_delay
--
-- Placeholders {silver}, {reference}, {reform_date} and {target_s} are filled
-- in by warehouse.py. The whole database is rebuilt on every run (a few
-- seconds), which keeps it simple and always consistent with silver.
-- ============================================================================

-- ── Staging: one row per incident / per mobilisation, duplicates removed ────
CREATE OR REPLACE TABLE stg_incident AS
SELECT *
FROM read_parquet('{silver}/incidents__*.parquet', union_by_name = true)
WHERE call_at IS NOT NULL
QUALIFY row_number() OVER (PARTITION BY incident_number ORDER BY call_at DESC) = 1;

CREATE OR REPLACE TABLE stg_mobilisation AS
SELECT *
FROM read_parquet('{silver}/mobilisations__*.parquet', union_by_name = true)
WHERE mobilised_at IS NOT NULL
QUALIFY row_number() OVER (
    PARTITION BY coalesce(resource_mobilisation_id, incident_number || '|' || CAST(mobilised_at AS VARCHAR) || '|' || coalesce(resource_code, ''))
    ORDER BY mobilised_at DESC) = 1;

-- ── Dimensions ──────────────────────────────────────────────────────────────
CREATE OR REPLACE TABLE dim_date AS
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER)            AS date_key,
    CAST(d AS DATE)                                   AS date,
    year(d)                                           AS year,
    month(d)                                          AS month,
    strftime(d, '%Y-%m')                              AS year_month,
    monthname(d)                                      AS month_name,
    isodow(d)                                         AS day_of_week,   -- 1 = Monday
    dayname(d)                                        AS day_name,
    isodow(d) >= 6                                    AS is_weekend,
    CASE WHEN month(d) IN (12, 1, 2) THEN 'Winter'
         WHEN month(d) IN (3, 4, 5)  THEN 'Spring'
         WHEN month(d) IN (6, 7, 8)  THEN 'Summer'
         ELSE 'Autumn' END                            AS season,
    CASE WHEN CAST(d AS DATE) < DATE '{reform_date}'
         THEN 'Before 2014 closures' ELSE 'After 2014 closures' END AS reform_period
FROM range(TIMESTAMP '2009-01-01', current_date + INTERVAL 1 DAY, INTERVAL 1 DAY) AS t(d);

CREATE OR REPLACE TABLE dim_borough AS
SELECT
    code                    AS borough_code,
    borough                 AS borough_name,
    upper(borough)          AS borough_name_upper,
    population_2021,
    density_2021_per_km2
FROM read_csv('{reference}/census_2021_boroughs.csv', header = true);

CREATE OR REPLACE TABLE dim_incident_type AS
SELECT
    row_number() OVER (ORDER BY incident_group, stop_code, special_service_type) AS incident_type_key,
    incident_group,          -- Fire / False Alarm / Special Service
    stop_code,               -- more detail, e.g. "Primary Fire", "AFA"
    special_service_type     -- e.g. "RTC", "Flooding" (special services only)
FROM (SELECT DISTINCT incident_group, stop_code, special_service_type FROM stg_incident);

CREATE OR REPLACE TABLE dim_station AS
WITH seen AS (
    SELECT station_name,
           arg_max(station_code, mobilised_at) AS station_code,
           min(mobilised_at)                   AS first_seen,
           max(mobilised_at)                   AS last_seen
    FROM stg_mobilisation
    WHERE station_name IS NOT NULL
    GROUP BY station_name
), ref AS (
    SELECT * FROM read_csv('{reference}/stations.csv', header = true)
)
SELECT
    row_number() OVER (ORDER BY s.station_name) AS station_key,
    s.station_name,
    s.station_code,
    ref.borough,
    ref.latitude,
    ref.longitude,
    coalesce(ref.status, 'not in station list')  AS status,
    coalesce(ref.status = 'closed in 2014', false) AS closed_in_2014,
    s.first_seen,
    s.last_seen
FROM seen s
LEFT JOIN ref ON lower(trim(ref.station)) = lower(trim(s.station_name));

CREATE OR REPLACE TABLE dim_delay AS
SELECT delay_code_id, any_value(delay_description) AS delay_description
FROM stg_mobilisation
WHERE delay_code_id IS NOT NULL
GROUP BY delay_code_id;

CREATE OR REPLACE TABLE dim_weather_hour AS
SELECT * FROM {weather_source};

-- ── Facts ───────────────────────────────────────────────────────────────────
CREATE OR REPLACE TABLE fact_incident AS
SELECT
    i.incident_number,
    CAST(strftime(i.call_at, '%Y%m%d') AS INTEGER) AS date_key,
    i.call_at,
    coalesce(i.hour_of_call, hour(i.call_at))      AS hour_of_call,
    date_trunc('hour', i.call_at)                  AS weather_hour,
    i.borough_code,
    i.ward_code,
    i.ward_name,
    t.incident_type_key,
    i.property_category,
    i.property_type,
    i.latitude,
    i.longitude,
    i.station_ground,
    i.first_pump_s,
    i.first_pump_station,
    i.second_pump_s,
    i.num_pumps_attending,
    i.pump_count,
    i.pump_minutes,
    i.notional_cost_gbp,
    i.num_calls,
    i.first_pump_s <= {target_s}                   AS within_target
FROM stg_incident i
LEFT JOIN dim_incident_type t
       ON t.incident_group IS NOT DISTINCT FROM i.incident_group
      AND t.stop_code IS NOT DISTINCT FROM i.stop_code
      AND t.special_service_type IS NOT DISTINCT FROM i.special_service_type;

CREATE OR REPLACE TABLE fact_mobilisation AS
SELECT
    m.resource_mobilisation_id,
    m.incident_number,
    CAST(strftime(m.mobilised_at, '%Y%m%d') AS INTEGER) AS date_key,
    m.mobilised_at,
    m.mobile_at,
    m.arrived_at,
    s.station_key,
    m.resource_code,
    m.deployed_from,          -- "Home Station" or "Other Station"
    m.pump_order,             -- 1 = first engine to arrive
    m.turnout_s,              -- call received -> engine leaves
    m.travel_s,               -- engine leaves -> engine arrives
    m.attendance_s,           -- turnout + travel
    m.delay_code_id,
    m.performance_reporting
FROM stg_mobilisation m
LEFT JOIN dim_station s ON s.station_name = m.station_name;

DROP TABLE stg_incident;
DROP TABLE stg_mobilisation;
