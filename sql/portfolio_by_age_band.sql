-- Portfolio profile by five-year age band of the annuitant.
SELECT
    age_band,
    COUNT(*)                                   AS n_policies,
    SUM((sex = 'M')::INTEGER)::BIGINT          AS n_male,
    SUM((sex = 'F')::INTEGER)::BIGINT          AS n_female,
    ROUND(AVG(at_minimum::INTEGER), 3)         AS share_at_minimum,
    SUM(pension_cop)                           AS monthly_pension_cop
FROM policies_banded
GROUP BY age_band, age_band_order
ORDER BY age_band_order;
