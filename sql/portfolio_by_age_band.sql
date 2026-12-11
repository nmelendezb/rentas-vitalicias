-- Portfolio profile by five-year age band of the annuitant.
WITH banded AS (
    SELECT
        *,
        CASE
            WHEN age < 60 THEN '<60'
            WHEN age >= 85 THEN '85+'
            ELSE CAST(5 * (age // 5) AS VARCHAR) || '-' || CAST(5 * (age // 5) + 4 AS VARCHAR)
        END AS age_band,
        LEAST(GREATEST(age, 59), 85) // 5      AS band_order
    FROM policies
)
SELECT
    age_band,
    COUNT(*)                                   AS n_policies,
    SUM((sex = 'M')::INTEGER)::BIGINT          AS n_male,
    SUM((sex = 'F')::INTEGER)::BIGINT          AS n_female,
    ROUND(AVG(at_minimum::INTEGER), 3)         AS share_at_minimum,
    SUM(pension_cop)                           AS monthly_pension_cop
FROM banded
GROUP BY age_band, band_order
ORDER BY band_order;
