-- M3 - The 12 business questions (DuckDB). Blocks are parsed by answer_questions.py.

-- === Q1 === Delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS delivered_orders
FROM read_parquet('data/cleaned/orders_clean.parquet');

-- === Q2 === Net GMV (GMV - refunds) by city since launch, ranked
WITH g AS (
  SELECT city, SUM(gmv) AS gmv
  FROM read_parquet('data/cleaned/orders_clean.parquet')
  WHERE is_since_launch GROUP BY city
),
r AS (
  SELECT city, SUM(refund_gmv) AS refunds
  FROM read_parquet('data/cleaned/refunds.parquet')
  WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY city
)
SELECT COALESCE(g.city, r.city) AS city,
       ROUND(COALESCE(g.gmv, 0) - COALESCE(r.refunds, 0), 2) AS net_gmv
FROM g FULL OUTER JOIN r ON g.city = r.city
ORDER BY net_gmv DESC;

-- === Q3 === Night share of orders since launch (%)
SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM read_parquet('data/cleaned/orders_clean.parquet')
WHERE is_since_launch;

-- === Q4 === AOV (GMV) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, ROUND(AVG(gmv), 2) AS aov
FROM read_parquet('data/cleaned/orders_clean.parquet')
WHERE is_since_launch GROUP BY band ORDER BY band;

-- === Q5 === On-time % (delivered <= promised) night vs day since launch
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM read_parquet('data/cleaned/orders_clean.parquet')
WHERE is_since_launch GROUP BY band ORDER BY band;

-- === Q6 === Contribution margin per order night vs day since launch (incl. 0-order store-nights)
WITH rider AS (
  SELECT hour, rider_cost_per_order FROM read_csv_auto('data/raw/cost_rider_by_hour.csv')
),
no AS (
  SELECT o.store_id, o.ist_date, COUNT(*) AS n,
         SUM(o.net_revenue - r.rider_cost_per_order - 7.0) AS cm
  FROM read_parquet('data/cleaned/orders_clean.parquet') o
  JOIN rider r ON o.hour = r.hour
  WHERE o.is_night AND o.is_since_launch
  GROUP BY o.store_id, o.ist_date
),
spine AS (
  SELECT s.store_id, d.ist_date
  FROM (SELECT store_id FROM read_csv_auto('data/raw/stores.csv') WHERE night_enabled) s
  CROSS JOIN (SELECT DISTINCT ist_date FROM read_parquet('data/cleaned/orders_clean.parquet') WHERE is_since_launch) d
),
nt AS (
  SELECT (SELECT COALESCE(SUM(cm), 0) FROM no) - 2300.0 * (SELECT COUNT(*) FROM spine) AS total_cm,
         (SELECT COALESCE(SUM(n), 0) FROM no) AS n_orders
),
dt AS (
  SELECT SUM(o.net_revenue - r.rider_cost_per_order - 7.0) AS total_cm, COUNT(*) AS n_orders
  FROM read_parquet('data/cleaned/orders_clean.parquet') o
  JOIN rider r ON o.hour = r.hour
  WHERE NOT o.is_night AND o.is_since_launch
)
SELECT 'night' AS band, ROUND(total_cm / n_orders, 2) AS cm_per_order FROM nt
UNION ALL
SELECT 'day', ROUND(total_cm / n_orders, 2) FROM dt;

-- === Q7 === City with the most negative contribution margin per night order
WITH rider AS (
  SELECT hour, rider_cost_per_order FROM read_csv_auto('data/raw/cost_rider_by_hour.csv')
),
no AS (
  SELECT o.store_id, o.ist_date, COUNT(*) AS n,
         SUM(o.net_revenue - r.rider_cost_per_order - 7.0) AS cm
  FROM read_parquet('data/cleaned/orders_clean.parquet') o
  JOIN rider r ON o.hour = r.hour
  WHERE o.is_night AND o.is_since_launch
  GROUP BY o.store_id, o.ist_date
),
spine AS (
  SELECT s.store_id, s.city, d.ist_date
  FROM (SELECT store_id, city FROM read_csv_auto('data/raw/stores.csv') WHERE night_enabled) s
  CROSS JOIN (SELECT DISTINCT ist_date FROM read_parquet('data/cleaned/orders_clean.parquet') WHERE is_since_launch) d
)
SELECT city,
       ROUND((SUM(COALESCE(no.cm, 0)) - 2300.0 * COUNT(*)) / NULLIF(SUM(COALESCE(no.n, 0)), 0), 2) AS cm_per_night_order
FROM spine LEFT JOIN no USING (store_id, ist_date)
GROUP BY city ORDER BY cm_per_night_order ASC;

-- === Q8 === Night repeat rate (% of night buyers with >=2 night orders since launch)
WITH nb AS (
  SELECT customer_id, COUNT(*) AS c
  FROM read_parquet('data/cleaned/orders_clean.parquet')
  WHERE is_night AND is_since_launch GROUP BY customer_id
)
SELECT ROUND(100.0 * SUM(CASE WHEN c >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM nb;

-- === Q9 === Refund rate (refunded GMV / GMV %) night vs day since launch
WITH g AS (
  SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS band, SUM(gmv) AS gmv
  FROM read_parquet('data/cleaned/orders_clean.parquet')
  WHERE is_since_launch GROUP BY band
),
r AS (
  SELECT CASE WHEN date_part('hour', created_at_ist) BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END AS band,
         SUM(refund_gmv) AS refunds
  FROM read_parquet('data/cleaned/refunds.parquet')
  WHERE created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY band
)
SELECT g.band, ROUND(100.0 * r.refunds / g.gmv, 2) AS refund_rate_pct
FROM g JOIN r USING (band) ORDER BY g.band;

-- === Q10 === Duplicate order rows removed
SELECT (SELECT COUNT(*) FROM read_csv_auto('data/raw/orders.csv'))
     - (SELECT COUNT(DISTINCT order_id) FROM read_csv_auto('data/raw/orders.csv')) AS duplicate_rows_removed;

-- === Q11 === Raw rows with UTC timestamps
SELECT COUNT(*) AS utc_rows
FROM read_csv_auto('data/raw/orders.csv', all_varchar = true)
WHERE source_system = 'legacy_pos' OR created_at LIKE '%Z';

-- === Q12 === Night orders per assigned user & % lift (free_delivery vs control)
WITH a AS (
  SELECT customer_id, experiment_group FROM read_csv_auto('data/raw/experiment_assignment.csv')
),
n AS (
  SELECT customer_id, COUNT(*) AS c
  FROM read_parquet('data/cleaned/orders_clean.parquet')
  WHERE is_night AND is_since_launch GROUP BY customer_id
),
j AS (
  SELECT a.experiment_group, COALESCE(n.c, 0) AS c
  FROM a LEFT JOIN n USING (customer_id)
)
SELECT experiment_group, ROUND(SUM(c) * 1.0 / COUNT(*), 4) AS night_orders_per_user
FROM j GROUP BY experiment_group;
