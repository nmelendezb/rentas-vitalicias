-- Portfolio profile by pension band, in multiples of the minimum wage (SMMLV).
WITH banded AS (
    SELECT
        *,
        CASE
            WHEN pension_smmlv = 1 THEN '1 SMMLV'
            WHEN pension_smmlv <= 2 THEN '(1, 2]'
            WHEN pension_smmlv <= 4 THEN '(2, 4]'
            WHEN pension_smmlv <= 10 THEN '(4, 10]'
            ELSE '> 10'
        END AS pension_band,
        CASE
            WHEN pension_smmlv = 1 THEN 1
            WHEN pension_smmlv <= 2 THEN 2
            WHEN pension_smmlv <= 4 THEN 3
            WHEN pension_smmlv <= 10 THEN 4
            ELSE 5
        END AS band_order
    FROM policies
)
SELECT
    pension_band,
    COUNT(*)                                            AS n_policies,
    ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 4)          AS share_policies,
    SUM(pension_cop)                                    AS monthly_pension_cop,
    ROUND(SUM(pension_cop) / SUM(SUM(pension_cop)) OVER (), 4) AS share_pension_cop,
    ROUND(AVG(age), 1)                                  AS mean_age
FROM banded
GROUP BY pension_band, band_order
ORDER BY band_order;
