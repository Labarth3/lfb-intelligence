-- ============================================================================
-- Gold tables: small, ready-to-analyse summaries exported to data/gold/*.csv.
-- Each block starts with "-- name: <table>" and is one SELECT.
-- Times are in seconds; "first pump" = first fire engine to arrive, timed
-- by the LFB from the moment the engine is sent to its arrival. This is the
-- measure behind the LFB's attendance standards: first engine within an
-- average of 6 minutes, second within an average of 8 minutes, and first
-- engine within 10 minutes on at least 90% of occasions.
-- ============================================================================

-- name: monthly_london
WITH inc AS (
    SELECT d.year_month,
           count(*)                                                    AS incidents,
           count(*) FILTER (WHERE t.incident_group = 'Fire')            AS fires,
           count(*) FILTER (WHERE t.incident_group = 'False Alarm')     AS false_alarms,
           count(*) FILTER (WHERE t.incident_group = 'Special Service') AS special_services,
           round(avg(f.first_pump_s), 1)                               AS first_pump_mean_s,
           quantile_cont(f.first_pump_s, 0.5)                          AS first_pump_median_s,
           quantile_cont(f.first_pump_s, 0.9)                          AS first_pump_p90_s,
           round(100 * avg(CAST(f.within_target AS INTEGER)), 2)       AS pct_within_6min,
           round(100 * avg(CAST(f.first_pump_s <= 600 AS INTEGER)), 2)  AS pct_within_10min,
           round(avg(f.second_pump_s), 1)                              AS second_pump_mean_s,
           round(sum(f.notional_cost_gbp) FILTER (WHERE t.incident_group = 'False Alarm'))
                                                                       AS false_alarm_notional_cost_gbp,
           count(f.first_pump_s)                                       AS incidents_with_first_pump,
           count(f.second_pump_s)                                      AS incidents_with_second_pump
    FROM fact_incident f
    JOIN dim_date d USING (date_key)
    LEFT JOIN dim_incident_type t USING (incident_type_key)
    GROUP BY d.year_month
), mob AS (
    SELECT d.year_month,
           count(*)                                         AS mobilisations,
           -- turnout and travel of the first engine, on the same engines (both known)
           round(avg(m.turnout_s) FILTER (WHERE m.pump_order = 1 AND m.turnout_s IS NOT NULL
                                                AND m.travel_s IS NOT NULL), 1) AS first_pump_turnout_mean_s,
           round(avg(m.travel_s)  FILTER (WHERE m.pump_order = 1 AND m.turnout_s IS NOT NULL
                                                AND m.travel_s IS NOT NULL), 1) AS first_pump_travel_mean_s,
           count(*)               FILTER (WHERE m.pump_order = 1 AND m.turnout_s IS NOT NULL
                                                AND m.travel_s IS NOT NULL)     AS first_pump_mobilisations
    FROM fact_mobilisation m
    JOIN dim_date d USING (date_key)
    GROUP BY d.year_month
)
SELECT inc.* EXCLUDE (pct_within_10min, second_pump_mean_s, false_alarm_notional_cost_gbp,
                      incidents_with_first_pump, incidents_with_second_pump),
       mob.mobilisations, mob.first_pump_turnout_mean_s, mob.first_pump_travel_mean_s,
       CASE WHEN inc.year_month < strftime(DATE '{reform_date}', '%Y-%m')
            THEN 'Before 2014 closures' ELSE 'After 2014 closures' END AS reform_period,
       inc.pct_within_10min, inc.second_pump_mean_s, inc.false_alarm_notional_cost_gbp,
       inc.incidents_with_first_pump, inc.incidents_with_second_pump, mob.first_pump_mobilisations
FROM inc LEFT JOIN mob USING (year_month)
ORDER BY year_month;

-- name: monthly_borough
SELECT d.year_month,
       f.borough_code,
       b.borough_name,
       count(*)                                              AS incidents,
       round(1000.0 * count(*) / any_value(b.population_2021), 3) AS incidents_per_1000_residents,
       round(avg(f.first_pump_s), 1)                         AS first_pump_mean_s,
       quantile_cont(f.first_pump_s, 0.5)                    AS first_pump_median_s,
       round(100 * avg(CAST(f.within_target AS INTEGER)), 2) AS pct_within_6min,
       round(100 * avg(CAST(f.first_pump_s <= 600 AS INTEGER)), 2) AS pct_within_10min,
       count(*) FILTER (WHERE t.incident_group = 'Fire')        AS fires,
       count(*) FILTER (WHERE t.incident_group = 'False Alarm') AS false_alarms,
       round(sum(f.first_pump_s), 0)                         AS first_pump_total_s,
       count(f.first_pump_s)                                 AS incidents_with_first_pump
FROM fact_incident f
JOIN dim_date d USING (date_key)
LEFT JOIN dim_borough b USING (borough_code)
LEFT JOIN dim_incident_type t USING (incident_type_key)
WHERE f.borough_code IS NOT NULL
GROUP BY d.year_month, f.borough_code, b.borough_name
ORDER BY d.year_month, b.borough_name;

-- name: station_monthly
SELECT d.year_month,
       s.station_name,
       s.station_code,
       s.status,
       s.closed_in_2014,
       count(*)                                                     AS mobilisations,
       count(*) FILTER (WHERE m.pump_order = 1)                     AS first_to_arrive,
       count(*) FILTER (WHERE m.deployed_from = 'Other Station')    AS sent_from_elsewhere,
       round(avg(m.attendance_s) FILTER (WHERE m.pump_order = 1), 1) AS first_pump_attendance_mean_s,
       round(avg(m.turnout_s), 1)                                   AS turnout_mean_s,
       round(avg(m.travel_s), 1)                                    AS travel_mean_s
FROM fact_mobilisation m
JOIN dim_date d USING (date_key)
JOIN dim_station s USING (station_key)
GROUP BY ALL
ORDER BY d.year_month, s.station_name;

-- name: daily_london_weather
WITH inc AS (
    SELECT d.date,
           count(*)                                                AS incidents,
           count(*) FILTER (WHERE t.incident_group = 'Fire')        AS fires,
           count(*) FILTER (WHERE t.special_service_type ILIKE '%flood%') AS flooding_calls,
           count(*) FILTER (WHERE t.special_service_type = 'RTC')   AS road_traffic_collisions,
           round(avg(f.first_pump_s), 1)                           AS first_pump_mean_s,
           round(100 * avg(CAST(f.within_target AS INTEGER)), 2)   AS pct_within_6min
    FROM fact_incident f
    JOIN dim_date d USING (date_key)
    LEFT JOIN dim_incident_type t USING (incident_type_key)
    GROUP BY d.date
), w AS (
    SELECT CAST(hour AS DATE)            AS date,
           round(avg(temperature_2m), 1) AS temp_mean_c,
           max(temperature_2m)           AS temp_max_c,
           round(sum(precipitation), 1)  AS precipitation_mm,
           round(sum(snowfall), 1)       AS snowfall_cm,
           max(wind_speed_10m)           AS wind_max_kmh
    FROM dim_weather_hour
    GROUP BY 1
)
SELECT inc.*, w.temp_mean_c, w.temp_max_c, w.precipitation_mm, w.snowfall_cm, w.wind_max_kmh
FROM inc LEFT JOIN w USING (date)
ORDER BY date;

-- name: incidents_by_hour_and_weekday
SELECT d.day_of_week,
       d.day_name,
       f.hour_of_call,
       count(*)                                              AS incidents,
       round(avg(f.first_pump_s), 1)                         AS first_pump_mean_s,
       round(100 * avg(CAST(f.within_target AS INTEGER)), 2) AS pct_within_6min
FROM fact_incident f
JOIN dim_date d USING (date_key)
GROUP BY ALL
ORDER BY d.day_of_week, f.hour_of_call;

-- name: delay_reasons_yearly
SELECT d.year,
       coalesce(dl.delay_description, 'No delay recorded') AS delay_reason,
       count(*)                                             AS mobilisations,
       round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY d.year), 2) AS share_pct
FROM fact_mobilisation m
JOIN dim_date d USING (date_key)
LEFT JOIN dim_delay dl USING (delay_code_id)
GROUP BY d.year, delay_reason
ORDER BY d.year, mobilisations DESC;
