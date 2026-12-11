-- Reserve of a scenario broken down by sex, age band, pension band and spouse.
-- One row per (dimension, bucket); every dimension adds up to the total reserve.
-- Parameter: $1 = scenario.
WITH joined AS (
    SELECT b.*, r.reserve_cop, r.annuity_factor
    FROM reserves AS r
    JOIN policies_banded AS b USING (policy_id)
    WHERE r.scenario = $1
),
cuts AS (
    SELECT 'sex' AS dimension, sex AS bucket, 0 AS bucket_order, * FROM joined
    UNION ALL
    SELECT 'age_band', age_band, age_band_order, * FROM joined
    UNION ALL
    SELECT 'pension_band', pension_band, pension_band_order, * FROM joined
    UNION ALL
    SELECT 'spouse', CASE WHEN has_spouse THEN 'with spouse' ELSE 'single' END,
           has_spouse::INTEGER, * FROM joined
)
SELECT
    dimension,
    bucket,
    COUNT(*)                                                          AS n_policies,
    SUM(reserve_cop)                                                  AS reserve_cop,
    ROUND(SUM(reserve_cop) / SUM(SUM(reserve_cop)) OVER (PARTITION BY dimension), 4)
                                                                      AS share_of_reserve,
    ROUND(AVG(annuity_factor), 2)                                     AS mean_annuity_factor
FROM cuts
GROUP BY dimension, bucket, bucket_order
ORDER BY dimension, bucket_order, bucket;
