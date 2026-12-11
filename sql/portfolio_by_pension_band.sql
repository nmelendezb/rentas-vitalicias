-- Portfolio profile by pension band, in multiples of the minimum wage (SMMLV).
SELECT
    pension_band,
    COUNT(*)                                                   AS n_policies,
    ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 4)                 AS share_policies,
    SUM(pension_cop)                                           AS monthly_pension_cop,
    ROUND(SUM(pension_cop) / SUM(SUM(pension_cop)) OVER (), 4) AS share_pension_cop,
    ROUND(AVG(age), 1)                                         AS mean_age
FROM policies_banded
GROUP BY pension_band, pension_band_order
ORDER BY pension_band_order;
